// =============================================================================
//  PEL220 - Estufa em 3D (Three.js): o "agora" da estufa, como um gêmeo digital.
//  A cada 5 s lê api/estado (o servidor busca no Orion o Device, a AgriGreenhouse e
//  a WeatherObserved) e atualiza a cena:
//    - DHT22, sensor de solo e os dois BH1750: ponto colorido pelas faixas da alface;
//    - os dois ventiladores giram (fanState): o da frente puxa o ar de fora, o do fundo o joga para fora,
//      e linhas de corrente mostram o ar atravessando a estufa; as lâmpadas LED acendem (lampState);
//    - uma névoa azulada leve mostra a umidade do ar (relativeHumidity): cresce com a névoa dos bicos e,
//      com os ventiladores ligados, sai pelo do fundo;
//    - os aspersores no alto jogam água nos canteiros (pumpState); a terra escurece com a umidade (soilMoisture);
//    - a névoa sai dos bicos no alto e evapora (mistState);
//    - a água sobe e desce na caixa (tankWaterVolume) e a vazão medida aparece na bomba;
//    - a luz da cena segue o BH1750 do teto (dia e noite da simulação);
//    - os limites de cor vêm da AgriGreenhouse no Orion, não deste arquivo.
// =============================================================================
import * as THREE from './vendor/three-0.187.0.min.js';

const { OrbitControls } = THREE;

// --- medidas e faixas -------------------------------------------------------------
const C = 10, L = 5, H_PAREDE = 2.4, H_CUMEEIRA = 3.4;     // m: 10 × 5 = 50 m², como no modelo
const FRIO = 18;                                           // °C: abaixo disso, frio para a alface
const VPD_FAIXA = [0.45, 1.25, 1.5];                       // kPa: úmido | faixa | atenção | estresse
const LUX_SOL = 50000;                                     // lx: meio-dia lá fora, na simulação (escurece a cena à noite)
const NOITE_LUX = 500;                                     // lx no teto: abaixo disso é noite
const RESERVA = 0.4;                                       // fração da caixa: laranja abaixo disso (vermelho: o mínimo)
const VAZAO_BAIXA = 12.5;                                  // L/min: ≈ 70 % dos 18 L/min de projeto (o alerta do Orion)
const PADRAO = { fanOnTemperature: 24, fanOffTemperature: 22,
                 irrigationOnSoilMoisture: 30, irrigationOffSoilMoisture: 45, irrigationMinTankVolume: 100,
                 lampOnOutdoorIlluminance: 15000, lampOffOutdoorIlluminance: 20000,
                 mistOnVaporPressureDeficit: 1.25, mistOffVaporPressureDeficit: 0.95 };
const COR = { verde: 0x73bf69, azul: 0x5794f2, laranja: 0xff9830, vermelho: 0xf2495c,
              amarelo: 0xfade2a, cinza: 0x8e8e8e, roxo: 0xb877d9, ouro: 0xf2cc0c, nevoa: 0x3fb8af };
const CSS = Object.fromEntries(Object.entries(COR).map(([k, v]) => [k, '#' + v.toString(16).padStart(6, '0')]));

const marcadores = [];                                     // pontos coloridos que pulsam
let semente = 20261119;                                    // sorteio fixo: a cena é sempre a mesma
const sorteio = () => (semente = (semente * 16807) % 2147483647) / 2147483647;

// --- cena, câmera, controles --------------------------------------------------------
const cena = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(43, innerWidth / innerHeight, 0.1, 200);
camera.position.set(-14.0, 11.5, 13.2);                    // de cima e do lado da porta, como na versão SVG

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
document.getElementById('cena').appendChild(renderer.domElement);

const controles = new OrbitControls(camera, renderer.domElement);   // os cartões não pegam o mouse
controles.target.set(-1.7, 0.9, 0.9);                      // enquadra a estufa, a torre da caixa e os arbustos
controles.enableDamping = true;
controles.maxPolarAngle = Math.PI * 0.48;
controles.minDistance = 4;
controles.maxDistance = 34;

// --- luz: sol, céu e noite ----------------------------------------------------------
const ceu = new THREE.HemisphereLight(0xdff0ff, 0x4d4030, 0.9);
const sol = new THREE.DirectionalLight(0xfff1d6, 2.4);
sol.position.set(-9, 15, 7);
sol.castShadow = true;
sol.shadow.mapSize.set(2048, 2048);
Object.assign(sol.shadow.camera, { left: -13, right: 13, top: 13, bottom: -13, near: 1, far: 50 });
sol.shadow.bias = -0.0004;
const noite = new THREE.AmbientLight(0x7d8fc4, 0.22);
cena.add(ceu, sol, noite);
const CEU_DIA = new THREE.Color(0xbfd9ee), CEU_NOITE = new THREE.Color(0x0e1a2b);
cena.background = CEU_DIA.clone();
cena.fog = new THREE.Fog(cena.background.clone(), 40, 95);

// --- materiais ------------------------------------------------------------------------
const mat = {
  grama: new THREE.MeshStandardMaterial({ color: 0x1c3320, roughness: 1 }),       // as cores da versão SVG
  lote: new THREE.MeshStandardMaterial({ color: 0x24432a, roughness: 1 }),
  brita: new THREE.MeshStandardMaterial({ color: 0x4a4d53, roughness: 1 }),
  calha: new THREE.MeshStandardMaterial({ color: 0xd4ff3a, emissive: 0xd4ff3a, emissiveIntensity: 0.35 }),
  torre: new THREE.MeshStandardMaterial({ color: 0x7a3a1e, roughness: 0.9 }),
  estrado: new THREE.MeshStandardMaterial({ color: 0xa5582f, roughness: 0.9 }),
  arbusto: new THREE.MeshStandardMaterial({ color: 0x6fbf3f, roughness: 0.8 }),
  metal: new THREE.MeshStandardMaterial({ color: 0xc9ced6, roughness: 0.45, metalness: 0.6 }),
  filme: new THREE.MeshPhysicalMaterial({ color: 0xeef8ff, roughness: 0.15, transparent: true, opacity: 0.13,
                                          side: THREE.DoubleSide, depthWrite: false }),
  madeira: new THREE.MeshStandardMaterial({ color: 0x8a6440, roughness: 0.9 }),
  terra: new THREE.MeshStandardMaterial({ color: 0x4a3427, roughness: 1 }),
  tubo: new THREE.MeshStandardMaterial({ color: 0x2b3036, roughness: 0.5, emissive: COR.azul, emissiveIntensity: 0 }),
  caixa: new THREE.MeshStandardMaterial({ color: 0x9aa3ad, roughness: 0.6 }),
  branco: new THREE.MeshStandardMaterial({ color: 0xf2f2f2, roughness: 0.5 }),
  placaAzul: new THREE.MeshStandardMaterial({ color: 0x2c5282, roughness: 0.5 }),
  placaPreta: new THREE.MeshStandardMaterial({ color: 0x1a202c, roughness: 0.5 }),
  casca: new THREE.MeshPhysicalMaterial({ color: 0x9cc3ee, roughness: 0.3, transparent: true, opacity: 0.22,
                                          side: THREE.DoubleSide, depthWrite: false }),
  tampa: new THREE.MeshStandardMaterial({ color: 0x1f4f8f, roughness: 0.5 }),
  agua: new THREE.MeshStandardMaterial({ color: 0x1f7fe0, roughness: 0.15, transparent: true, opacity: 0.88,
                                         emissive: 0x0f4fa0, emissiveIntensity: 0.3 }),
  pa: new THREE.MeshStandardMaterial({ color: 0x3a4048, roughness: 0.4, metalness: 0.5 }),
  paVent: new THREE.MeshStandardMaterial({ color: 0x8e8e8e, roughness: 0.5 }),    // verde com o ventilador ligado
  led: new THREE.MeshStandardMaterial({ color: 0xfff3dd, emissive: 0xfff1dc, emissiveIntensity: 0 }),
  ledCorpo: new THREE.MeshStandardMaterial({ color: 0x2d3238, roughness: 0.5, metalness: 0.4 }),
  tuboNevoa: new THREE.MeshStandardMaterial({ color: 0x3a4048, roughness: 0.5, emissive: COR.nevoa, emissiveIntensity: 0 }),
};
const TERRA_SECA = new THREE.Color(0x7b5b42), TERRA_MOLHADA = new THREE.Color(0x352619);

// --- ajudantes ------------------------------------------------------------------------
const v = (x, y, z) => new THREE.Vector3(x, y, z);
const EIXO_Y = v(0, 1, 0);

function malha(geo, material, x, y, z, { sombra = true, recebe = false, pai = cena } = {}) {
  const m = new THREE.Mesh(geo, material);
  m.position.set(x, y, z);
  m.castShadow = sombra;
  m.receiveShadow = recebe;
  pai.add(m);
  return m;
}

function entre(geo, a, b, material) {                  // peça esticada de a até b (eixo Y da geometria)
  const d = new THREE.Vector3().subVectors(b, a);
  const m = new THREE.Mesh(geo, material);
  m.position.copy(a).addScaledVector(d, 0.5);
  m.quaternion.setFromUnitVectors(EIXO_Y, d.clone().normalize());
  m.castShadow = true;
  cena.add(m);
  return m;
}
const barra = (a, b, e = 0.06, material = mat.metal) =>
  entre(new THREE.BoxGeometry(e, a.distanceTo(b), e), a, b, material);
const cano = (a, b, r = 0.016, material = mat.tubo) =>
  entre(new THREE.CylinderGeometry(r, r, a.distanceTo(b), 10), a, b, material);

// --- chão --------------------------------------------------------------------------------
malha(new THREE.CircleGeometry(60, 64), mat.grama, 0, 0, 0, { sombra: false, recebe: true }).rotation.x = -Math.PI / 2;
// o lote (21 × 14 m) com o quadriculado de 1 m, como na versão SVG
malha(new THREE.PlaneGeometry(21, 14), mat.lote, -0.5, 0.004, 0, { sombra: false, recebe: true }).rotation.x = -Math.PI / 2;
{
  const p = [];
  for (let x = -11; x <= 10; x += 1) p.push(x, 0.008, -7, x, 0.008, 7);
  for (let z = -7; z <= 7; z += 1) p.push(-11, 0.008, z, 10, 0.008, z);
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
  cena.add(new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color: 0x3d6b45, transparent: true, opacity: 0.35 })));
}
malha(new THREE.BoxGeometry(C + 0.3, 0.03, L + 0.3), mat.brita, 0, 0.015, 0, { sombra: false, recebe: true });

// --- estrutura: arcos a cada 1,25 m, calhas, cumeeira (como na versão SVG) ---------------
for (let x = -C / 2; x <= C / 2 + 1e-6; x += 1.25) {
  for (const s of [-1, 1]) {
    barra(v(x, 0, s * L / 2), v(x, H_PAREDE, s * L / 2));
    barra(v(x, H_PAREDE, s * L / 2), v(x, H_CUMEEIRA, 0), 0.055);
  }
}
for (const [y, z] of [[H_PAREDE, -L / 2], [H_CUMEEIRA, 0], [0.06, -L / 2], [0.06, L / 2]]) {
  barra(v(-C / 2, y, z), v(C / 2, y, z), 0.05);
}
barra(v(-C / 2, H_PAREDE, L / 2), v(C / 2, H_PAREDE, L / 2), 0.045, mat.calha);  // calha da frente, em destaque

// --- filme plástico: laterais, telhado e oitões (porta fechada na frente, um ventilador no alto de cada oitão) ---
const DY = H_CUMEEIRA - H_PAREDE;
for (const s of [-1, 1]) {
  malha(new THREE.PlaneGeometry(C, H_PAREDE), mat.filme, 0, H_PAREDE / 2, s * L / 2, { sombra: false });
  const telhado = malha(new THREE.PlaneGeometry(C, Math.hypot(L / 2, DY)), mat.filme,
                        0, H_PAREDE + DY / 2, s * L / 4, { sombra: false });
  telhado.rotation.x = Math.atan2(-s * L / 2, DY);
}
const PORTA = { largura: 1.2, altura: 2.1 };
const VENT = { y: 2.76, lado: 0.75 };                // ventiladores logo abaixo da cumeeira: o ar quente sobe
function oitao(x, ...furos) {
  const forma = new THREE.Shape();
  forma.moveTo(-L / 2, 0); forma.lineTo(L / 2, 0); forma.lineTo(L / 2, H_PAREDE);
  forma.lineTo(0, H_CUMEEIRA); forma.lineTo(-L / 2, H_PAREDE); forma.closePath();
  for (const [z0, z1, y0, y1] of furos) {
    const vazio = new THREE.Path();
    vazio.moveTo(z0, y0); vazio.lineTo(z1, y0); vazio.lineTo(z1, y1); vazio.lineTo(z0, y1); vazio.closePath();
    forma.holes.push(vazio);
  }
  const m = new THREE.Mesh(new THREE.ShapeGeometry(forma), mat.filme);
  m.rotation.y = Math.PI / 2;
  m.position.x = x;
  cena.add(m);
}
const FURO_VENT = [-VENT.lado / 2, VENT.lado / 2, VENT.y - VENT.lado / 2, VENT.y + VENT.lado / 2];
oitao(-C / 2, [-PORTA.largura / 2, PORTA.largura / 2, 0, PORTA.altura], FURO_VENT);
oitao(C / 2, FURO_VENT);
// a porta fica fechada: numa estufa, o ar só entra pelo ventilador da frente
for (const z of [-PORTA.largura / 2, PORTA.largura / 2]) barra(v(-C / 2, 0, z), v(-C / 2, PORTA.altura, z), 0.07);
barra(v(-C / 2, PORTA.altura, -PORTA.largura / 2), v(-C / 2, PORTA.altura, PORTA.largura / 2), 0.07);
malha(new THREE.BoxGeometry(0.025, PORTA.altura - 0.03, PORTA.largura - 0.05),            // folha de policarbonato
      new THREE.MeshPhysicalMaterial({ color: 0xcfe0ea, roughness: 0.35, transparent: true, opacity: 0.45,
                                       side: THREE.DoubleSide, depthWrite: false }),
      -C / 2, PORTA.altura / 2, 0, { sombra: false });
barra(v(-C / 2, 1.05, -PORTA.largura / 2), v(-C / 2, 1.05, PORTA.largura / 2), 0.05);    // travessa do meio
malha(new THREE.BoxGeometry(0.05, 0.03, 0.14), mat.metal, -C / 2 - 0.04, 0.95, PORTA.largura / 2 - 0.17);   // maçaneta

// --- canteiros e alfaces -------------------------------------------------------------
const CAMAS = [-1.6, 0, 1.6], COMP = 8.4, LARG = 1.0, ALT = 0.25, CX = 0.2;
for (const z of CAMAS) {
  malha(new THREE.BoxGeometry(COMP, ALT, LARG), mat.madeira, CX, ALT / 2, z, { recebe: true });
  malha(new THREE.BoxGeometry(COMP - 0.08, 0.02, LARG - 0.08), mat.terra, CX, ALT + 0.005, z, { sombra: false, recebe: true });
}
const POR_FILEIRA = 27;
const geoAlface = new THREE.SphereGeometry(0.15, 12, 8);
geoAlface.scale(1, 0.55, 1);
const alfaces = new THREE.InstancedMesh(geoAlface, new THREE.MeshStandardMaterial({ roughness: 0.8 }),
                                        CAMAS.length * 2 * POR_FILEIRA);
{
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), p = new THREE.Vector3(), e = new THREE.Vector3();
  const cor = new THREE.Color();
  let i = 0;
  for (const z of CAMAS) for (const dz of [-0.24, 0.24]) for (let k = 0; k < POR_FILEIRA; k++) {
    const escala = 0.8 + sorteio() * 0.35;
    p.set(CX - COMP / 2 + 0.3 + k * 0.3, ALT + 0.05, z + dz);
    q.setFromAxisAngle(EIXO_Y, sorteio() * Math.PI);
    alfaces.setMatrixAt(i, m4.compose(p, q, e.set(escala, escala, escala)));
    alfaces.setColorAt(i, cor.setHSL(0.26 + sorteio() * 0.06, 0.55 + sorteio() * 0.2, 0.34 + sorteio() * 0.12));
    i++;
  }
}
alfaces.castShadow = true;
alfaces.receiveShadow = true;
cena.add(alfaces);

// --- irrigação: caixa d'água e bomba do lado de fora; aspersores no alto, sobre os canteiros ---
// A água entra pela parede da frente (à esquerda da porta), sobe uma vez junto à parede, corre
// por um coletor no alto (acima da porta) e desce para os aspersores pelas linhas sobre os canteiros.
const XW = -C / 2 + 0.1;                             // junto à parede da frente, antes dos canteiros
const Z_ENTRADA = CAMAS[0] - 0.12;                   // à esquerda da porta
const Y_ASPERSAO = PORTA.altura + 0.15, Y_BICO = 1.68;   // linhas acima da porta; o aspersor pendurado num microtubo
const DZ_ASPERSAO = 0.3;                             // ao lado da barra de LED
const X_ASPERSORES = [-3.15, -1.05, 1.05, 3.15].map((dx) => CX + dx);   // 4 por canteiro: 12 × 90 L/h = 18 L/min
cano(v(-C / 2 - 1.0, 0.12, Z_ENTRADA), v(XW, 0.12, Z_ENTRADA), 0.02);                    // atravessa a parede
cano(v(XW, 0.12, Z_ENTRADA), v(XW, Y_ASPERSAO, Z_ENTRADA), 0.02);                        // sobe junto à parede
cano(v(XW, Y_ASPERSAO, Z_ENTRADA), v(XW, Y_ASPERSAO, CAMAS[2] + DZ_ASPERSAO), 0.018);    // coletor no alto
const ASPERSORES = [];
for (const z of CAMAS) {
  const zl = z + DZ_ASPERSAO;
  cano(v(XW, Y_ASPERSAO, zl), v(CX + COMP / 2 - 0.2, Y_ASPERSAO, zl), 0.014);             // linha sobre o canteiro
  for (const x of X_ASPERSORES) {
    cano(v(x, Y_ASPERSAO, zl), v(x, Y_BICO + 0.05, zl), 0.004, mat.metal);               // microtubo
    malha(new THREE.CylinderGeometry(0.03, 0.022, 0.05, 12), mat.placaPreta, x, Y_BICO + 0.025, zl, { sombra: false });
    ASPERSORES.push(v(x, Y_BICO, zl));
  }
}

// água: gotas que o aspersor gira e joga para os lados; a gravidade as leva até os canteiros
const POR_ASPERSOR = 120, N_GOTAS = ASPERSORES.length * POR_ASPERSOR;
const posGotas = new Float32Array(N_GOTAS * 3).fill(-10), velGotas = new Float32Array(N_GOTAS * 3);
const gotaViva = new Uint8Array(N_GOTAS);
const geoGotas = new THREE.BufferGeometry();
geoGotas.setAttribute('position', new THREE.BufferAttribute(posGotas, 3));
const gotas = new THREE.Points(geoGotas, new THREE.PointsMaterial({ color: 0x8fd0ff, size: 0.05, transparent: true,
                                                                     opacity: 0.85, depthWrite: false }));
gotas.frustumCulled = false;
cena.add(gotas);
function animarAspersao(ligada, dt) {
  for (let i = 0; i < N_GOTAS; i++) {
    const k = i * 3;
    if (!gotaViva[i]) {
      if (!ligada || Math.random() > dt * 6) { posGotas[k + 1] = -10; continue; }   // escondida embaixo do chão
      const a = ASPERSORES[Math.floor(i / POR_ASPERSOR)], ang = Math.random() * Math.PI * 2;
      const vh = 0.5 + Math.random() * 1.5;
      posGotas[k] = a.x; posGotas[k + 1] = a.y; posGotas[k + 2] = a.z;
      velGotas[k] = Math.cos(ang) * vh; velGotas[k + 1] = -0.2 - Math.random() * 0.5; velGotas[k + 2] = Math.sin(ang) * vh;
      gotaViva[i] = 1;
    }
    velGotas[k + 1] -= 9.8 * dt;
    posGotas[k] += velGotas[k] * dt; posGotas[k + 1] += velGotas[k + 1] * dt; posGotas[k + 2] += velGotas[k + 2] * dt;
    if (posGotas[k + 1] < ALT + 0.02) gotaViva[i] = 0;    // chegou à terra ou às folhas
  }
  geoGotas.attributes.position.needsUpdate = true;
}

// caixa d'água numa torre de madeira de 2,2 m, no mesmo lugar da versão SVG (à esquerda: não tampa as bombas)
// D 0,92 m: 500 L até 0,75 m de altura; o fundo do tanque fica a 2,4 m (torre + estrado)
const CAIXA = { x: -7.7, z: -2.6, r: 0.46, h: 0.95, hAgua: 0.75, base: 2.4 };
{ // torre: 4 pés inclinados (1,4 m no chão, 1,0 m no alto), travessas e X nas faces, estrado no topo
  const pe = (sx, sz, y) => { const a = 0.7 - 0.2 * y / 2.2; return v(CAIXA.x + sx * a, y, CAIXA.z + sz * a); };
  for (const [sx, sz] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) barra(pe(sx, sz, 0), pe(sx, sz, 2.2), 0.1, mat.torre);
  for (const [[ax, az], [bx, bz]] of [[[-1, -1], [1, -1]], [[1, -1], [1, 1]], [[1, 1], [-1, 1]], [[-1, 1], [-1, -1]]]) {
    barra(pe(ax, az, 0.2), pe(bx, bz, 2.1), 0.06, mat.torre);
    barra(pe(bx, bz, 0.2), pe(ax, az, 2.1), 0.06, mat.torre);
    barra(pe(ax, az, 0.25), pe(bx, bz, 0.25), 0.07, mat.torre);
    barra(pe(ax, az, 2.05), pe(bx, bz, 2.05), 0.07, mat.torre);
  }
  malha(new THREE.BoxGeometry(1.24, CAIXA.base - 2.2, 1.24), mat.estrado, CAIXA.x, (2.2 + CAIXA.base) / 2, CAIXA.z);
}
// o tanque: transparente, para ver a água subir e descer, com o ultrassom na tampa
malha(new THREE.CylinderGeometry(CAIXA.r, CAIXA.r, CAIXA.h, 32, 1, true), mat.casca, CAIXA.x, CAIXA.base + CAIXA.h / 2, CAIXA.z, { sombra: false });
malha(new THREE.CylinderGeometry(CAIXA.r + 0.02, CAIXA.r + 0.02, 0.04, 32), mat.tampa, CAIXA.x, CAIXA.base + CAIXA.h + 0.02, CAIXA.z);
malha(new THREE.CylinderGeometry(CAIXA.r, CAIXA.r, 0.02, 32), mat.tampa, CAIXA.x, CAIXA.base + 0.01, CAIXA.z);
const agua = malha(new THREE.CylinderGeometry(CAIXA.r - 0.015, CAIXA.r - 0.015, 1, 32), mat.agua, CAIXA.x, CAIXA.base + 0.5, CAIXA.z, { sombra: false });
malha(new THREE.BoxGeometry(0.11, 0.04, 0.06), mat.placaAzul, CAIXA.x + 0.12, CAIXA.base + CAIXA.h + 0.06, CAIXA.z);   // placa do ultrassom
malha(new THREE.CylinderGeometry(0.03, 0.03, 0.07, 16), mat.placaPreta, CAIXA.x, CAIXA.base + CAIXA.h + 0.02, CAIXA.z);  // sonda
const mCaixa = marcador(CAIXA.x, CAIXA.base + CAIXA.h + 0.26, CAIXA.z);
const PE_CANO = v(CAIXA.x + 0.2, 0.12, CAIXA.z + 0.2);          // a saída da caixa desce pela torre até o chão
cano(v(PE_CANO.x, CAIXA.base, PE_CANO.z), PE_CANO, 0.02);
const medidor = malha(new THREE.CylinderGeometry(0.04, 0.04, 0.14, 16), mat.placaPreta, -C / 2 - 0.65, 0.12, CAMAS[0] - 0.12);
medidor.rotation.z = Math.PI / 2;                     // medidor de vazão no cano, depois da bomba
malha(new THREE.CylinderGeometry(0.022, 0.022, 0.05, 12), mat.branco, -C / 2 - 0.65, 0.18, CAMAS[0] - 0.12);
malha(new THREE.BoxGeometry(0.36, 0.24, 0.26), mat.caixa, -C / 2 - 1.15, 0.13, CAMAS[0] - 0.12);
const motor = malha(new THREE.CylinderGeometry(0.1, 0.1, 0.3, 18), mat.placaAzul, -C / 2 - 1.45, 0.13, CAMAS[0] - 0.12);
motor.rotation.z = Math.PI / 2;
cano(PE_CANO, v(-C / 2 - 1.33, 0.12, CAMAS[0] - 0.12), 0.02);
const luzBomba = malha(new THREE.SphereGeometry(0.05, 16, 12),
                       new THREE.MeshStandardMaterial({ color: COR.azul, emissive: COR.azul, emissiveIntensity: 0.05 }),
                       -C / 2 - 1.15, 0.3, CAMAS[0] - 0.12, { sombra: false });

// --- dois ventiladores, um no alto de cada oitão, no mesmo relé (fanState) -------------------
// Trabalham em par: o da frente (sobre a porta) puxa o ar de fora e o do fundo joga o ar quente para fora.
// Com a porta fechada, o ar atravessa a estufa de ponta a ponta.
const XE = C / 2;
const rotores = [];
function ventilador(x, fora) {                       // fora: o lado de fora do oitão (-1 na frente, +1 no fundo)
  const a = VENT.lado / 2, y = VENT.y, s = VENT.lado;
  for (const [p, q] of [[v(x, y - a, -a), v(x, y - a, a)], [v(x, y + a, -a), v(x, y + a, a)],
                        [v(x, y - a, -a), v(x, y + a, -a)], [v(x, y - a, a), v(x, y + a, a)]]) {
    barra(p, q, 0.07, mat.caixa);
  }
  const grade = malha(new THREE.TorusGeometry(0.43 * s, 0.012, 8, 48), mat.metal, x + fora * 0.04, y, 0, { sombra: false });
  grade.rotation.y = Math.PI / 2;
  const rotor = new THREE.Group();
  rotor.position.set(x - fora * 0.02, y, 0);
  cena.add(rotor);
  const cubo = malha(new THREE.CylinderGeometry(0.07 * s, 0.07 * s, 0.12, 16), mat.pa, 0, 0, 0, { pai: rotor });
  cubo.rotation.z = Math.PI / 2;
  for (let k = 0; k < 4; k++) {                     // 4 pás, como na versão SVG
    const braco = new THREE.Group();
    braco.rotation.x = k * Math.PI / 2;
    const pa = malha(new THREE.BoxGeometry(0.02, 0.36 * s, 0.15 * s), mat.paVent, 0, 0.23 * s, 0, { pai: braco });
    pa.rotation.y = 0.45;                            // passo da pá
    rotor.add(braco);
  }
  rotores.push(rotor);
}
ventilador(-C / 2, -1);                              // entrada: puxa o ar de fora
ventilador(XE, 1);                                   // saída: joga o ar quente para fora

// --- o nó ESP32, na parede da frente ----------------------------------------------------
malha(new THREE.BoxGeometry(0.07, 0.26, 0.2), mat.caixa, -C / 2 + 0.06, 1.3, 1.55);
const led = malha(new THREE.SphereGeometry(0.022, 12, 8),
                  new THREE.MeshStandardMaterial({ color: COR.verde, emissive: COR.verde, emissiveIntensity: 0.1 }),
                  -C / 2 + 0.11, 1.4, 1.55, { sombra: false });

// --- lâmpadas LED sobre os canteiros (penduradas nos pórticos) -------------------------
const Y_LED = 2.1;
const alturaTelhado = (z) => H_PAREDE + (1 - Math.abs(z) / (L / 2)) * (H_CUMEEIRA - H_PAREDE);
const luzesLed = [];
const feixesLed = [];
mat.feixeLed = new THREE.MeshBasicMaterial({ color: 0xffe7a8, transparent: true, opacity: 0,
                                            depthWrite: false, blending: THREE.AdditiveBlending });
for (const z of CAMAS) {
  malha(new THREE.BoxGeometry(COMP - 0.6, 0.05, 0.12), mat.ledCorpo, CX, Y_LED, z);
  malha(new THREE.BoxGeometry(COMP - 0.7, 0.012, 0.08), mat.led, CX, Y_LED - 0.031, z, { sombra: false });
  for (const x of [-2, 0, 2]) cano(v(x + CX, Y_LED, z), v(x + CX, alturaTelhado(z), z), 0.004, mat.metal);
  for (const x of [-2.1, 2.5]) {
    const p = new THREE.PointLight(0xffe9c4, 0, 8, 1.1);       // mais forte e alcança mais longe
    p.position.set(x, Y_LED - 0.25, z);
    cena.add(p);
    luzesLed.push(p);
  }
  // feixe de luz visível do LED até o canteiro (só aparece com as lâmpadas ligadas)
  const hFeixe = Y_LED - 0.45;
  feixesLed.push(malha(new THREE.BoxGeometry(COMP - 0.7, hFeixe, 0.7), mat.feixeLed,
                       CX, Y_LED - 0.04 - hFeixe / 2, z, { sombra: false }));
}

// --- nebulização: bomba de pressão, duas linhas no alto e 10 bicos ---------------------
const Y_NEVOA = 2.3, Z_NEVOA = [-0.8, 0.8], X_BICOS = [-4, -2, 0, 2, 4];
malha(new THREE.BoxGeometry(0.22, 0.16, 0.18), mat.caixa, -C / 2 - 1.15, 0.09, -0.75);     // bomba de diafragma
cano(v(PE_CANO.x, 0.08, PE_CANO.z), v(-C / 2 - 1.26, 0.08, -0.75), 0.012, mat.tuboNevoa);
cano(v(-C / 2 - 1.04, 0.08, -0.75), v(-C / 2 + 0.25, 0.08, -0.75), 0.012, mat.tuboNevoa);
cano(v(-C / 2 + 0.25, 0.08, -0.75), v(-C / 2 + 0.25, Y_NEVOA, -0.75), 0.012, mat.tuboNevoa);
cano(v(-C / 2 + 0.25, Y_NEVOA, Z_NEVOA[0]), v(-C / 2 + 0.25, Y_NEVOA, Z_NEVOA[1]), 0.012, mat.tuboNevoa);
const BICOS = [];
for (const z of Z_NEVOA) {
  cano(v(-C / 2 + 0.25, Y_NEVOA, z), v(X_BICOS[X_BICOS.length - 1] + 0.3, Y_NEVOA, z), 0.012, mat.tuboNevoa);
  for (const x of X_BICOS) {
    malha(new THREE.CylinderGeometry(0.018, 0.01, 0.06, 10), mat.metal, x, Y_NEVOA - 0.04, z, { sombra: false });
    BICOS.push(v(x, Y_NEVOA - 0.08, z));
  }
}

// névoa: partículas que saem dos bicos, se espalham, descem devagar e evaporam (somem)
function escalaPontos() {                             // pixels por metro, a 1 m da câmera
  return renderer.getPixelRatio() * innerHeight / (2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)));
}
function texturaRedonda() {
  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const g = c.getContext('2d'), grad = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  grad.addColorStop(0, 'rgba(255,255,255,1)');
  grad.addColorStop(0.45, 'rgba(255,255,255,0.45)');
  grad.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = grad;
  g.fillRect(0, 0, 64, 64);
  return new THREE.CanvasTexture(c);
}
const POR_BICO = 80, N_NEVOA = BICOS.length * POR_BICO;
const posNevoa = new Float32Array(N_NEVOA * 3), alfaNevoa = new Float32Array(N_NEVOA), tamNevoa = new Float32Array(N_NEVOA);
const velNevoa = new Float32Array(N_NEVOA * 3), idadeNevoa = new Float32Array(N_NEVOA).fill(99);
const vidaNevoa = new Float32Array(N_NEVOA);
const geoNevoa = new THREE.BufferGeometry();
geoNevoa.setAttribute('position', new THREE.BufferAttribute(posNevoa, 3));
geoNevoa.setAttribute('alfa', new THREE.BufferAttribute(alfaNevoa, 1));
geoNevoa.setAttribute('tamanho', new THREE.BufferAttribute(tamNevoa, 1));
const TEXTURA_REDONDA = texturaRedonda();
function materialPontos(cor) {                       // pontos redondos com tamanho (m) e transparência próprios
  return new THREE.ShaderMaterial({
    uniforms: { mapa: { value: TEXTURA_REDONDA }, cor: { value: new THREE.Color(cor) }, escala: { value: escalaPontos() } },
    vertexShader: `attribute float alfa; attribute float tamanho; uniform float escala; varying float vAlfa;
      void main() { vAlfa = alfa; vec4 mv = modelViewMatrix * vec4(position, 1.0);
        gl_PointSize = tamanho * escala / -mv.z; gl_Position = projectionMatrix * mv; }`,
    fragmentShader: `uniform sampler2D mapa; uniform vec3 cor; varying float vAlfa;
      void main() { vec4 t = texture2D(mapa, gl_PointCoord); gl_FragColor = vec4(cor, t.a * vAlfa); }`,
    transparent: true, depthWrite: false,
  });
}
const nevoa = new THREE.Points(geoNevoa, materialPontos(0xf4f9ff));
nevoa.frustumCulled = false;
cena.add(nevoa);
function animarNevoa(ligada, dt) {
  for (let i = 0; i < N_NEVOA; i++) {
    if (idadeNevoa[i] >= vidaNevoa[i]) {
      if (!ligada || Math.random() > dt * 2.2) { alfaNevoa[i] = 0; continue; }   // nasce aos poucos
      const b = BICOS[Math.floor(i / POR_BICO)], ang = Math.random() * Math.PI * 2, abre = 0.25 + Math.random() * 0.35;
      posNevoa.set([b.x, b.y, b.z], i * 3);
      velNevoa.set([Math.cos(ang) * abre, -0.12 - Math.random() * 0.25, Math.sin(ang) * abre], i * 3);
      idadeNevoa[i] = 0;
      vidaNevoa[i] = 1.8 + Math.random() * 1.6;
    }
    idadeNevoa[i] += dt;
    const k = i * 3, f = idadeNevoa[i] / vidaNevoa[i];
    velNevoa[k] *= 1 - dt * 0.9; velNevoa[k + 2] *= 1 - dt * 0.9; velNevoa[k + 1] -= dt * 0.03;
    posNevoa[k] += velNevoa[k] * dt; posNevoa[k + 1] += velNevoa[k + 1] * dt; posNevoa[k + 2] += velNevoa[k + 2] * dt;
    alfaNevoa[i] = 0.8 * Math.min(1, f * 5) * (1 - f);     // aparece rápido e evapora no fim da vida
    tamNevoa[i] = 0.15 + 0.8 * f;                           // a gotícula vira nuvem
  }
  geoNevoa.attributes.position.needsUpdate = true;
  geoNevoa.attributes.alfa.needsUpdate = true;
  geoNevoa.attributes.tamanho.needsUpdate = true;
}

// vento: linhas de corrente, como numa simulação de fluxo de ar. O ar entra pelo ventilador da frente, desce e
// se abre sobre os três canteiros (leva o calor de perto das plantas), ondulando de leve, e se junta de novo para
// sair pelo ventilador do fundo. Com os ventiladores ligados, pulsos claros correm pelas linhas no sentido do ar.
const AR_X0 = -C / 2 - 1.3, AR_X1 = C / 2 + 1.5;
const tempoVento = { value: 0 }, forcaVento = { value: 0 };
const suave = THREE.MathUtils.smoothstep;
for (let a = 0; a < 3; a++) for (let b = 0; b < 3; b++) {      // a: o canteiro (a faixa na largura); b: a altura
  const zBoca = (a - 1) * 0.2, yBoca = VENT.y + (b - 1) * 0.2;  // por onde a linha passa na boca dos ventiladores
  const zCanteiro = CAMAS[a] + (b - 1) * 0.22, yCanteiro = 0.95 + b * 0.35;   // e sobre o canteiro
  const pts = [];
  for (let k = 0; k <= 60; k++) {
    const x = AR_X0 + (AR_X1 - AR_X0) * k / 60;
    const w = (x + C / 2) / C;
    const abre = suave(w, 0, 0.3) * (1 - suave(w, 0.7, 1));   // logo depois de entrar já se abre; perto da saída se junta
    const fora = Math.max(0, -C / 2 - x, x - C / 2);           // lá fora: funil na entrada, jato na saída
    const onda = abre * Math.sin(x * 0.9 + a * 2.1 + b * 1.3);  // o vento ondula de leve
    pts.push(new THREE.Vector3(
      x,
      yBoca + (yBoca - VENT.y) * 1.2 * fora + (yCanteiro - yBoca) * abre + 0.1 * onda,
      zBoca * (1 + 1.2 * fora) + (zCanteiro - zBoca) * abre + 0.14 * onda));
  }
  const material = new THREE.ShaderMaterial({
    uniforms: { tempo: tempoVento, forca: forcaVento, fase: { value: Math.random() }, cor: { value: new THREE.Color(0xe8f6ff) } },
    vertexShader: `varying float vU; void main() { vU = uv.x; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
    fragmentShader: `uniform float tempo, forca, fase; uniform vec3 cor; varying float vU;
      void main() {
        float f = fract(vU * 8.0 - tempo + fase);                          // 8 pulsos por linha, andando para o fundo
        float pulso = pow(f, 4.0);                                         // cabeça clara, cauda que some
        float bordas = smoothstep(0.0, 0.07, vU) * (1.0 - smoothstep(0.9, 1.0, vU));
        gl_FragColor = vec4(cor, forca * bordas * (0.16 + 0.84 * pulso));  // a linha fica de leve; o pulso corre por ela
      }`,
    transparent: true, depthWrite: false,
  });
  const linha = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 160, 0.03, 6, false), material);
  linha.frustumCulled = false;
  cena.add(linha);
}
function animarVento(forca, dt) {                    // forca: 0 parado, 1 com os ventiladores a toda
  forcaVento.value = forca;
  tempoVento.value += dt * 1.5 * forca;              // ~2,4 m/s na tela (só para ver o caminho do ar)
}

// umidade do ar: uma névoa azulada bem leve, mais densa quanto maior a umidade relativa do DHT22.
// A transpiração das alfaces solta umidade sobre os canteiros e a névoa dos bicos vira umidade no ar;
// com os ventiladores ligados, o ar úmido é levado para o fundo e sai pelo ventilador.
const N_UMID = 420;
const posUm = new Float32Array(N_UMID * 3), alfaUm = new Float32Array(N_UMID), tamUm = new Float32Array(N_UMID);
const velUm = new Float32Array(N_UMID * 3), idadeUm = new Float32Array(N_UMID), someUm = new Float32Array(N_UMID);
const estadoUm = new Uint8Array(N_UMID);             // 0 fora de uso, 1 no ar da estufa, 2 saindo pelo ventilador, 3 sumindo
const geoUm = new THREE.BufferGeometry();
geoUm.setAttribute('position', new THREE.BufferAttribute(posUm, 3));
geoUm.setAttribute('alfa', new THREE.BufferAttribute(alfaUm, 1));
geoUm.setAttribute('tamanho', new THREE.BufferAttribute(tamUm, 1));
const COR_UMIDADE = new THREE.Color(0xa9d4ff);
const umidade = new THREE.Points(geoUm, materialPontos(COR_UMIDADE));
umidade.frustumCulled = false;
cena.add(umidade);
function nascerUmidade(i, daNevoa) {
  const k = i * 3;
  if (daNevoa) {                                     // a névoa dos bicos evapora e vira umidade
    const b = BICOS[Math.floor(Math.random() * BICOS.length)];
    posUm.set([b.x + (Math.random() - 0.5) * 1.2, b.y - 0.1 - Math.random() * 0.6, b.z + (Math.random() - 0.5) * 1.0], k);
  } else {                                           // a transpiração sobe dos canteiros
    const z = CAMAS[Math.floor(Math.random() * CAMAS.length)] + (Math.random() - 0.5) * 0.9;
    posUm.set([CX + (Math.random() - 0.5) * (COMP - 0.6), ALT + 0.3 + Math.random() * 1.5, z], k);
  }
  velUm.set([(Math.random() - 0.5) * 0.12, 0.02 + Math.random() * 0.05, (Math.random() - 0.5) * 0.12], k);
  idadeUm[i] = 0; someUm[i] = 1; estadoUm[i] = 1;
  tamUm[i] = 0.8 + Math.random() * 0.8;
}
function animarUmidade(densidade, forca, comNevoa, dt) {
  let noAr = 0;
  for (let i = 0; i < N_UMID; i++) if (estadoUm[i] === 1) noAr++;
  const alvo = Math.round(N_UMID * densidade);
  let nascer = Math.min(Math.max(0, alvo - noAr), Math.ceil(N_UMID * dt * (comNevoa ? 0.5 : 0.25)));   // aos poucos
  let sumir = forca > 0.3 ? 0 : Math.min(Math.max(0, noAr - alvo), Math.ceil(N_UMID * dt * 0.15));   // ventilando, sai pelo fundo
  const xFundo = C / 2 - 0.15, boca = VENT.lado / 2;
  for (let i = 0; i < N_UMID; i++) {
    const k = i * 3;
    if (estadoUm[i] === 0) {
      if (nascer <= 0) { alfaUm[i] = 0; continue; }
      nascerUmidade(i, comNevoa && Math.random() < 0.7);
      nascer--;
    } else if (estadoUm[i] === 1 && sumir > 0) {
      estadoUm[i] = 3; sumir--;
    }
    idadeUm[i] += dt;
    // o ar parado mexe pouco: um passeio lento, que sobe devagar (o ar úmido e quente sobe)
    velUm[k] += (Math.random() - 0.5) * 0.2 * dt; velUm[k + 1] += (Math.random() - 0.52) * 0.1 * dt; velUm[k + 2] += (Math.random() - 0.5) * 0.2 * dt;
    for (let d = 0; d < 3; d++) velUm[k + d] *= 1 - dt * 0.3;
    let x = posUm[k] + velUm[k] * dt, y = posUm[k + 1] + velUm[k + 1] * dt, z = posUm[k + 2] + velUm[k + 2] * dt;
    if (forca > 0.01) {                              // ventilando: o ar anda para o fundo e se junta na boca do ventilador
      const w = THREE.MathUtils.clamp((x + C / 2) / C, 0, 1), puxa = forca * 2.5 * w * w * w;
      x += forca * 1.3 * dt;
      y += (VENT.y - y) * puxa * dt;
      z += -z * puxa * dt;
    }
    if (estadoUm[i] !== 2) {                         // dentro da estufa: o filme segura o ar
      if (x > xFundo) {
        if (forca > 0.3 && Math.abs(z) < boca && Math.abs(y - VENT.y) < boca) estadoUm[i] = 2;
        else { x = xFundo; velUm[k] = -Math.abs(velUm[k]); }
      }
      if (estadoUm[i] !== 2) {
        x = Math.max(x, -C / 2 + 0.15);
        z = THREE.MathUtils.clamp(z, -L / 2 + 0.15, L / 2 - 0.15);
        y = THREE.MathUtils.clamp(y, ALT + 0.15, alturaTelhado(z) - 0.2);
      }
    } else {
      x += forca * 1.2 * dt;                         // lá fora, o jato leva e a umidade se dilui
      if (forca < 0.3) estadoUm[i] = 3;              // os ventiladores pararam: o que estava saindo se dilui ali
    }
    posUm[k] = x; posUm[k + 1] = y; posUm[k + 2] = z;
    let a = 0.2 * Math.min(1, idadeUm[i] / 1.5);
    if (estadoUm[i] === 2) {
      const fora = (x - C / 2) / 1.8;
      a *= Math.max(0, 1 - fora);
      if (fora >= 1) estadoUm[i] = 0;
    } else if (estadoUm[i] === 3) {
      someUm[i] -= dt / 2;
      a *= Math.max(0, someUm[i]);
      if (someUm[i] <= 0) estadoUm[i] = 0;
    }
    alfaUm[i] = estadoUm[i] === 0 ? 0 : a;
  }
  geoUm.attributes.position.needsUpdate = true;
  geoUm.attributes.alfa.needsUpdate = true;
  geoUm.attributes.tamanho.needsUpdate = true;
}

// --- sensores: haste, placa e um ponto colorido pela faixa ------------------------------
function marcador(x, y, z) {
  const m = malha(new THREE.SphereGeometry(0.08, 24, 16),
                  new THREE.MeshStandardMaterial({ color: COR.cinza, emissive: COR.cinza, emissiveIntensity: 0.7, roughness: 0.3 }),
                  x, y, z, { sombra: false });
  marcadores.push(m);
  return m;
}
function pintar(m, nome) {
  m.material.color.setHex(COR[nome]);
  m.material.emissive.setHex(COR[nome]);
}

const DHT = v(1.4, 0, -0.8);                         // corredor entre os canteiros 1 e 2
cano(v(DHT.x, 0, DHT.z), v(DHT.x, 1.45, DHT.z), 0.018, mat.metal);
malha(new THREE.BoxGeometry(0.06, 0.1, 0.045), mat.branco, DHT.x, 1.5, DHT.z);
const mDht = marcador(DHT.x, 1.7, DHT.z);

const SOLO = v(2.6, 0, 1.6);                         // no canteiro da frente
malha(new THREE.BoxGeometry(0.03, 0.16, 0.012), mat.placaPreta, SOLO.x, ALT + 0.06, SOLO.z);
const mSolo = marcador(SOLO.x, ALT + 0.3, SOLO.z);

const BH = v(-2.4, 0, -0.8);                         // corredor entre os canteiros 1 e 2
cano(v(BH.x, 0, BH.z), v(BH.x, 1.15, BH.z), 0.018, mat.metal);
malha(new THREE.BoxGeometry(0.06, 0.01, 0.06), mat.placaAzul, BH.x, 1.16, BH.z);
const mBh = marcador(BH.x, 1.36, BH.z);

const BH_TETO = v(1.0, H_CUMEEIRA, 0);               // no teto, do lado de fora do filme, olhando para o céu
cano(v(BH_TETO.x, H_CUMEEIRA, 0), v(BH_TETO.x, H_CUMEEIRA + 0.12, 0), 0.012, mat.metal);
malha(new THREE.BoxGeometry(0.06, 0.01, 0.06), mat.placaAzul, BH_TETO.x, H_CUMEEIRA + 0.125, 0);
const mBhTeto = marcador(BH_TETO.x, H_CUMEEIRA + 0.3, 0);
pintar(mBhTeto, 'roxo');

const FORA = v(3.6, 0, L / 2 + 1.9);                 // estação do clima, do lado de fora
cano(v(FORA.x, 0, FORA.z), v(FORA.x, 1.8, FORA.z), 0.025, mat.metal);
for (let k = 0; k < 4; k++) malha(new THREE.CylinderGeometry(0.12, 0.12, 0.035, 20), mat.branco, FORA.x, 1.82 + k * 0.06, FORA.z);
const mFora = marcador(FORA.x, 2.2, FORA.z);
pintar(mFora, 'roxo');

// arbustos do lote na frente, como na versão SVG
for (const [x, z] of [[-8.5, 3.2], [-8, 4.4], [-7.2, 5.2]]) {
  malha(new THREE.SphereGeometry(0.35, 20, 14), mat.arbusto, x, 0.35, z);
}

// --- cartões: os mesmos da versão SVG, em duas colunas fixas, com uma linha até o objeto ----
// A ordem e os pontos de ligação são os da versão SVG (svg.html: LUGAR e ANCORAS).
const ESQUERDA = ['bh', 'lampadas', 'caixa', 'bomba', 'esp', 'nevoa'];
const DIREITA = ['vent', 'teto', 'dht', 'fora', 'solo'];
const ANCORAS = {
  bh: v(BH.x, 1.4, BH.z), lampadas: v(-2, Y_LED, CAMAS[2]), caixa: v(CAIXA.x, CAIXA.base + CAIXA.h + 0.45, CAIXA.z),
  bomba: v(-C / 2 - 1.15, 0.32, CAMAS[0] - 0.12), esp: v(-C / 2 + 0.06, 1.5, 1.55), nevoa: v(-C / 2 - 1.15, 0.27, -0.75),
  vent: v(XE, VENT.y + VENT.lado / 2 + 0.08, 0), teto: v(BH_TETO.x, H_CUMEEIRA + 0.38, 0), dht: v(DHT.x, 1.7, DHT.z),
  fora: v(FORA.x, 2.2, FORA.z), solo: v(SOLO.x, ALT + 0.35, SOLO.z),
};
const SVGNS = 'http://www.w3.org/2000/svg';
const ligacoes = document.getElementById('ligacoes');
const rot = {};
for (const [lista, coluna] of [[ESQUERDA, 'col-esq'], [DIREITA, 'col-dir']]) {
  for (const nome of lista) {
    const div = document.createElement('div');
    div.className = 'cartao';
    div.innerHTML = '<div class="c-faixa"></div><div class="c-tit"></div>' +
                    '<div class="c-val"><i class="c-bola"></i><span></span></div><div class="c-det"></div>';
    document.getElementById(coluna).appendChild(div);
    const linha = document.createElementNS(SVGNS, 'polyline');
    const ponta = document.createElementNS(SVGNS, 'circle');
    ponta.setAttribute('r', 3);
    ligacoes.append(linha, ponta);
    rot[nome] = { div, linha, ponta, esquerda: coluna === 'col-esq', ancora: ANCORAS[nome],
                  faixa: div.children[0], tit: div.children[1], bola: div.children[2].children[0],
                  val: div.children[2].children[1], det: div.children[3] };
  }
}
// a coluna da esquerda começa logo abaixo do quadro do título
function posicionarColunas() {
  document.getElementById('col-esq').style.top = `${document.getElementById('hud').getBoundingClientRect().bottom + 12}px`;
}
posicionarColunas();

// a cada quadro: projeta o ponto 3D na tela e liga o cartão a ele (cotovelo de 24 px, como no SVG)
const projetado = new THREE.Vector3();
function desenharLigacoes() {
  for (const c of Object.values(rot)) {
    projetado.copy(c.ancora).project(camera);
    const visivel = projetado.z < 1 && Math.abs(projetado.x) < 1.2 && Math.abs(projetado.y) < 1.2;
    c.linha.style.display = c.ponta.style.display = visivel ? '' : 'none';
    if (!visivel) continue;
    const ax = (projetado.x + 1) / 2 * innerWidth, ay = (1 - projetado.y) / 2 * innerHeight;
    const r = c.div.getBoundingClientRect();
    const bx = c.esquerda ? r.right : r.left, by = r.top + r.height / 2, cx = bx + (c.esquerda ? 24 : -24);
    c.linha.setAttribute('points', `${bx},${by} ${cx},${by} ${ax.toFixed(1)},${ay.toFixed(1)}`);
    c.ponta.setAttribute('cx', ax.toFixed(1));
    c.ponta.setAttribute('cy', ay.toFixed(1));
  }
}

// --- dados: api/estado a cada 5 s -------------------------------------------------------
const num = (x, casas = 1) => x == null ? '—' :
  Number(x).toLocaleString('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas });
const escapar = (t) => String(t).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function corTemperatura(t, e) {
  if (t == null) return 'cinza';
  if (t < FRIO) return 'azul';
  return t >= e.fanOnTemperature ? 'vermelho' : 'verde';
}
function corSolo(m, e) {
  if (m == null) return 'cinza';
  if (m < e.irrigationOnSoilMoisture) return 'vermelho';
  return m >= e.irrigationOffSoilMoisture ? 'azul' : 'verde';
}
function corVpd(x) {
  if (x == null) return 'cinza';
  if (x < VPD_FAIXA[0]) return 'azul';
  if (x < VPD_FAIXA[1]) return 'verde';
  return x < VPD_FAIXA[2] ? 'laranja' : 'vermelho';
}
function preencher(c, cor, titulo, valor, detalhe = '') {     // o mesmo cartão da versão SVG
  c.faixa.style.background = CSS[cor];
  c.bola.style.background = CSS[cor];
  c.tit.textContent = titulo;
  c.val.textContent = valor;
  c.det.textContent = detalhe;
}

let alvoLuz = 1, luzAtual = 1, alvoGiro = 0, giro = 0, bombaLigada = false, alvoAgua = 0.95, nivel = 0.95;
let alvoMolhado = 0.5, molhado = 0.5, lampadasLigadas = false, brilhoLed = 0, nevoaLigada = false;
let alvoUmidade = 0.3, umidadeAtual = 0.3;           // 0 a 1: quanto da névoa de umidade está no ar
let ultimaResposta = 0, ultimaMedida = null, falha = null, semNo = false, primeira = true, acelerado = false;

// --- o gêmeo digital (estufa/gemeo): o que ele prevê, decide e estranha -------------------------
function mostrarGemeo(g) {
  const caixa = document.getElementById('gemeo');
  if (!g) {
    caixa.innerHTML = '<h2>Gêmeo digital</h2><p class="fraco">aguardando o serviço gemeo (http://localhost:3004)…</p>';
    return;
  }
  const n = (x, c = 1) => x == null ? '—' :
    Number(x).toLocaleString('pt-BR', { minimumFractionDigits: c, maximumFractionDigits: c });
  const comanda = String(g.twinMode || '').startsWith('gemeo');
  const anomalia = g.anomaly && g.anomaly !== 'nenhuma';
  const irriga = g.hoursToIrrigation == null ? 'nenhuma prevista em 24 h'
    : g.hoursToIrrigation === 0 ? 'agora' : `em ${n(g.hoursToIrrigation)} h`;
  const agua = g.nextIrrigationWater == null ? ''
    : ` · ${n(g.nextIrrigationWater, 0)} L (a caixa vai a ${n(g.tankAfterNextIrrigation, 0)} L)`;
  caixa.innerHTML =
    `<h2>Gêmeo digital <span class="selo ${comanda ? 'ok' : ''}">${comanda ? 'observa e comanda' : 'só observa: sombra'}</span></h2>` +
    `<p><b>Daqui a 1 h:</b> ${n(g.temperatureForecast1h)} ± ${n(g.temperatureForecast1hUncertainty)} °C · solo ${n(g.soilMoistureForecast1h)} % · VPD ${n(g.vpdForecast1h, 2)} kPa</p>` +
    `<p><b>Acerto:</b> a previsão de 1 h erra, em média, ${n(g.forecastMae1h, 2)} °C</p>` +
    `<p><b>Próxima irrigação:</b> ${irriga}${agua}</p>` +
    `<p><b>Última decisão:</b> ${escapar(g.lastDecision || '—')} <span class="fraco">· ${n(g.decisionsCount, 0)} no total</span></p>` +
    `<p><b>Comandos:</b> ${n(g.commandsConfirmed, 0)} confirmados pela ESP32 · ${n(g.commandsUnconfirmed, 0)} sem confirmação <span class="fraco">· notificações repetidas ${n(g.droppedNotifications, 0)}, medidas perdidas ${n(g.lostMeasurements, 0)}</span></p>` +
    `<p class="${anomalia ? 'alerta' : ''}"><b>Anomalia:</b> ${escapar(g.anomaly || '—')}</p>`;
}

// Sensor colateral de cada acionador: o relé manda, o sensor confirma. A ESP32 compara os dois a cada medida
// (fanCheck, pumpCheck, lampCheck, mistCheck = OK | FALHA). O que a cena mostra é o que o SENSOR diz:
// com FALHA, a carga está no estado contrário ao do relé (relé ligado e motor parado, ou contato colado).
function conferencia(no, estado, check, leitura, sensor) {
  const rele = no[estado] === 'ON', falha = no[check] === 'FALHA';
  return {
    rele, falha, real: falha ? !rele : rele, leitura,
    valor: `FALHA · relé ${rele ? 'ON' : 'OFF'}, ${leitura}`,
    motivo: rele ? `relé ligado e o ${sensor} não confirma` : `relé desligado e o ${sensor} acusa carga: contato colado?`,
    ok: no[check] === 'OK' ? `${sensor} confirma: ${leitura}` : `${sensor}: ${leitura}`,
  };
}

function aplicar(estado) {
  if (window.narrar) narrar(estado);                  // modo tudo (narrador.js)
  if (window.modos) modos(estado);                    // seletor de modo (modos.js)
  mostrarGemeo(estado.gemeo);
  const no = estado.no || {}, clima = estado.clima || {};
  const e = Object.assign({}, PADRAO, estado.estufa || {});
  semNo = !estado.no;
  const t = no.temperature, h = no.relativeHumidity, vpd = no.vaporPressureDeficit;
  const solo = no.soilMoisture, lux = no.illuminance, luxFora = no.outdoorIlluminance;
  const cLamp = conferencia(no, 'lampState', 'lampCheck', `${num(no.lampCurrent, 1)} A`, 'ACS712');
  const cNevoa = conferencia(no, 'mistState', 'mistCheck', `${num(no.mistPressure, 1)} bar`, 'pressostato');
  const cVent = conferencia(no, 'fanState', 'fanCheck', `${num(no.fanSpeed, 0)} rpm`, 'tacômetro');
  const cBomba = conferencia(no, 'pumpState', 'pumpCheck', `${num(no.waterFlow)} L/min`, 'medidor de vazão');
  lampadasLigadas = cLamp.real;                       // a cena mostra o que o sensor confirma
  nevoaLigada = cNevoa.real;
  alvoUmidade = h == null ? 0.3 : Math.min(1, Math.max(0.05, (h - 0.45) / 0.45));   // UR 45 % quase nada, 90 % cheia

  const ct = corTemperatura(t, e), cv = corVpd(vpd), cs = corSolo(solo, e);
  pintar(mDht, ct);
  preencher(rot.dht, ct, 'DHT22 · ar', `${num(t)} °C`,
            `UR ${h == null ? '—' : num(h * 100, 0)} % · VPD ${num(vpd, 2)} kPa (${cv === 'verde' ? 'na faixa' : 'fora da faixa'})`);
  pintar(mSolo, cs);
  preencher(rot.solo, cs, 'Sensor de solo', `${num(solo)} %`,
            `aspersão liga < ${e.irrigationOnSoilMoisture} % · desliga ≥ ${e.irrigationOffSoilMoisture} %`);
  alvoMolhado = solo == null ? 0.5 : Math.min(1, Math.max(0, (solo - 25) / 25));   // terra mais escura

  const ceuLux = luxFora != null ? luxFora : (lux == null ? null : lux / 0.68);     // sem o sensor do teto, estima
  const dia = ceuLux != null && ceuLux > NOITE_LUX;
  const cb = lampadasLigadas ? 'ouro' : dia ? 'amarelo' : 'cinza';
  pintar(mBh, cb);
  preencher(rot.bh, cb, 'BH1750 · dentro', `${num(lux == null ? null : lux / 1000)} klx`,
            lampadasLigadas ? (dia ? 'sol + lâmpadas' : 'lâmpadas') : dia ? 'sol · entra no DLI' : 'noite');
  preencher(rot.teto, 'roxo', 'BH1750 · teto (lá fora)', `${num(luxFora == null ? null : luxFora / 1000)} klx`,
            dia ? 'só o sol · decide as lâmpadas' : 'noite');
  alvoLuz = ceuLux == null ? 1 : Math.min(1, Math.max(0, ceuLux / LUX_SOL));

  preencher(rot.lampadas, cLamp.falha ? 'vermelho' : lampadasLigadas ? 'ouro' : 'cinza',
            `Lâmpadas LED · ${num(no.lampRatedPower, 0)} W`,
            cLamp.falha ? cLamp.valor : `${cLamp.rele ? 'Ligadas' : 'Desligadas'} · ${cLamp.leitura}`,
            cLamp.falha ? cLamp.motivo : `${cLamp.ok} · ligam < ${num(e.lampOnOutdoorIlluminance / 1000, 0)} klx no teto`);
  preencher(rot.nevoa, cNevoa.falha ? 'vermelho' : nevoaLigada ? 'nevoa' : 'cinza',
            `Nebulização · ${num(no.mistRatedPower, 0)} W · ${num(no.mistFlowRate, 0)} L/h`,
            cNevoa.falha ? cNevoa.valor : `${cNevoa.rele ? 'Ligada' : 'Desligada'} · ${cNevoa.leitura}`,
            cNevoa.falha ? cNevoa.motivo : `${cNevoa.ok} · liga VPD ≥ ${num(e.mistOnVaporPressureDeficit, 2)} kPa`);

  const ventOn = cVent.real;                           // gira o que o tacômetro vê girar
  alvoGiro = ventOn ? 16 : 0;
  mat.paVent.color.setHex(cVent.falha ? COR.vermelho : ventOn ? COR.verde : COR.cinza);   // vermelho: relé e tacômetro não batem
  preencher(rot.vent, cVent.falha ? 'vermelho' : ventOn ? 'verde' : 'cinza', `2 ventiladores · ${num(no.fanRatedPower, 0)} W`,
            cVent.falha ? cVent.valor : `${cVent.rele ? 'Ligados' : 'Desligados'} · ${cVent.leitura}`,
            cVent.falha ? cVent.motivo : `${cVent.ok} · liga ≥ ${e.fanOnTemperature} °C · desliga ≤ ${e.fanOffTemperature} °C`);

  const capacidade = no.tankCapacity || 500, litros = no.tankWaterVolume, minimo = e.irrigationMinTankVolume;
  const noMinimo = litros != null && litros < minimo;         // a ESP32 bloqueia a bomba: não roda a seco
  bombaLigada = cBomba.real;                          // a água só corre se o medidor de vazão vê
  mat.tubo.color.setHex(bombaLigada ? 0x3ea8ff : 0x2b3036);
  preencher(rot.bomba, cBomba.falha || noMinimo ? 'vermelho' : bombaLigada ? 'azul' : 'cinza',
            `Aspersão · bomba ${num(no.pumpRatedPower, 0)} W`,
            cBomba.falha ? cBomba.valor : `${cBomba.rele ? 'Ligada' : noMinimo ? 'Bloqueada' : 'Desligada'} · ${cBomba.leitura}`,
            cBomba.falha ? cBomba.motivo
              : noMinimo ? `caixa abaixo de ${num(minimo, 0)} L: não roda a seco`
              : bombaLigada && no.waterFlow != null && no.waterFlow < VAZAO_BAIXA
                ? 'vazão baixa: filtro ou cano entupido?' : cBomba.ok);

  const fracaoCaixa = litros == null ? 0 : Math.min(1, Math.max(0, litros / capacidade));
  const cc = litros == null ? 'cinza' : noMinimo ? 'vermelho' : fracaoCaixa < RESERVA ? 'laranja' : 'verde';
  pintar(mCaixa, cc);
  preencher(rot.caixa, cc, `Caixa d'água · ${num(capacidade, 0)} L`, `${num(litros, 0)} L`,
            `${num(fracaoCaixa * 100, 0)} % · ${noMinimo ? 'bomba bloqueada' : 'ultrassom na tampa'}`);
  alvoAgua = fracaoCaixa;

  const medida = no.TimeInstant ? new Date(no.TimeInstant) : null;   // o cartão da ESP32 é feito em mostrarStatus
  // modo demonstração (bash estufa/demo.sh): a ESP32 publica mais rápido que os 5 s normais
  if (medida && ultimaMedida && medida > ultimaMedida) acelerado = (medida - ultimaMedida) < 4000;
  ultimaMedida = medida;
  led.material.emissiveIntensity = 3;

  preencher(rot.fora, 'roxo', `Lá fora · ${clima.source || 'sem leitura'}`, `${num(clima.temperature)} °C`,
            `UR ${clima.relativeHumidity == null ? '—' : num(clima.relativeHumidity * 100, 0)} %`);

  if (primeira) {                                   // ao abrir a página, já começa no estado certo
    luzAtual = alvoLuz;
    giro = alvoGiro;
    umidadeAtual = alvoUmidade;
    nivel = alvoAgua;
    molhado = alvoMolhado;
    brilhoLed = lampadasLigadas ? 1 : 0;
    primeira = false;
  }
}

function mostrarStatus() {
  const el = document.getElementById('status');
  if (falha) {
    el.innerHTML = `<span class="ponto" style="background:${CSS.vermelho}"></span>Sem resposta do Orion: ${escapar(falha)}`;
  } else if (semNo) {
    el.innerHTML = `<span class="ponto" style="background:${CSS.laranja}"></span>A ESP32 ainda não mandou medidas. ` +
                   `Rode <b>bash estufa/subir.sh</b>.`;
  } else if (ultimaResposta) {
    // idade da medida: verde até 15 s, laranja até 60 s, vermelho depois (os limiares do painel e da versão SVG)
    const idade = ultimaMedida ? Math.max(0, Math.round((Date.now() - ultimaMedida) / 1000)) : null;
    const c = idade == null ? 'cinza' : idade < 15 ? 'verde' : idade < 60 ? 'laranja' : 'vermelho';
    led.material.color.setHex(COR[c]);
    led.material.emissive.setHex(COR[c]);
    preencher(rot.esp, c, 'ESP32-001 · nó', idade == null ? 'sem medidas' : `medida há ${idade} s`,
              ultimaMedida ? `às ${ultimaMedida.toLocaleTimeString('pt-BR')} · ` +
                             (acelerado ? 'demonstração: tempo acelerado' : 'publica a cada 5 s') : '');
    el.innerHTML = `<span class="ponto" style="background:${CSS[c]}"></span>Orion respondeu há ` +
                   `${Math.round((Date.now() - ultimaResposta) / 1000)} s` +
                   (acelerado ? ' · <b style="color:#ff9830">MODO DEMONSTRAÇÃO: tempo acelerado</b>' : '');
  }
}

async function atualizar() {
  try {
    const resposta = await fetch('api/estado', { cache: 'no-store' });
    const estado = await resposta.json();
    if (!resposta.ok) throw new Error(estado.erro || `HTTP ${resposta.status}`);
    aplicar(estado);
    ultimaResposta = Date.now();
    falha = null;
  } catch (erro) {
    falha = erro.message;
  }
  mostrarStatus();
}
// lê a cada 2 s; com o tempo acelerado, a cada 0,5 s (a 8x, uma irrigação de 24 min simulados dura ~2,5 s
// na tela, e a narração do modo tudo não pode perder medidas)
(async function ciclo() { await atualizar(); setTimeout(ciclo, acelerado ? 500 : 2000); })();
setInterval(mostrarStatus, 1000);

// link para o painel: no Codespace, troca a porta 3003 pela 3002 no endereço
const link = document.getElementById('link-painel');
link.href = location.host.includes('-3003.')
  ? `${location.protocol}//${location.host.replace('-3003.', '-3002.')}/`
  : `${location.protocol}//${location.hostname}:3002/`;

// --- animação ------------------------------------------------------------------------------
const relogio = new THREE.Clock();
function aplicarLuz(f) {
  sol.intensity = 0.7 + 1.9 * f;            // à noite escurece, mas a estufa continua visível (como na versão SVG)
  ceu.intensity = 0.6 + 0.4 * f;
  cena.background.copy(CEU_NOITE).lerp(CEU_DIA, f);
  cena.fog.color.copy(cena.background);
}
renderer.setAnimationLoop(() => {
  const dt = Math.min(relogio.getDelta(), 0.05), t = relogio.elapsedTime;
  luzAtual += (alvoLuz - luzAtual) * Math.min(1, dt * 0.8);
  aplicarLuz(luzAtual);
  giro += (alvoGiro - giro) * Math.min(1, dt * 1.2);
  nivel += (alvoAgua - nivel) * Math.min(1, dt * 1.5);
  const hAgua = Math.max(0.005, CAIXA.hAgua * nivel);
  agua.scale.y = hAgua;
  agua.position.y = CAIXA.base + 0.02 + hAgua / 2;
  for (const r of rotores) r.rotation.x -= giro * dt;
  animarVento(giro / 16, dt);
  umidadeAtual += (alvoUmidade - umidadeAtual) * Math.min(1, dt * 0.5);
  animarUmidade(umidadeAtual, giro / 16, nevoaLigada, dt);
  umidade.material.uniforms.cor.value.copy(COR_UMIDADE).multiplyScalar(0.45 + 0.55 * luzAtual);   // à noite, mais apagada
  mat.tubo.emissiveIntensity = bombaLigada ? 0.55 + 0.35 * Math.sin(t * 5) : Math.max(0, mat.tubo.emissiveIntensity - dt);
  luzBomba.material.emissiveIntensity = bombaLigada ? 1.8 : 0.05;
  molhado += (alvoMolhado - molhado) * Math.min(1, dt * 1.5);
  mat.terra.color.copy(TERRA_SECA).lerp(TERRA_MOLHADA, molhado);
  animarAspersao(bombaLigada, dt);
  brilhoLed += ((lampadasLigadas ? 1 : 0) - brilhoLed) * Math.min(1, dt * 4);
  mat.led.emissiveIntensity = 6 * brilhoLed;                  // barra de LED bem acesa
  for (const p of luzesLed) p.intensity = 16 * brilhoLed;     // ilumina as plantas de verdade
  mat.feixeLed.opacity = 0.16 * brilhoLed;
  mat.tuboNevoa.emissiveIntensity = nevoaLigada ? 0.45 + 0.25 * Math.sin(t * 4)
                                                : Math.max(0, mat.tuboNevoa.emissiveIntensity - dt);
  animarNevoa(nevoaLigada, dt);
  led.material.emissiveIntensity = Math.max(0.1, led.material.emissiveIntensity - dt * 3);
  for (const m of marcadores) m.scale.setScalar(1 + 0.12 * Math.sin(t * 3 + m.position.x));
  controles.update();
  renderer.render(cena, camera);
  desenharLigacoes();
});

addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
  posicionarColunas();
  nevoa.material.uniforms.escala.value = umidade.material.uniforms.escala.value = escalaPontos();
});
