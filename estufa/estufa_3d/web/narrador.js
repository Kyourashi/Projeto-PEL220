/* =============================================================================
   PEL220 · Estufa: o narrador do modo TUDO NARRADO (botão na página ou bash estufa/demo.sh tudo)
   -----------------------------------------------------------------------------
   Uma faixa no alto da cena conta, um por um e na ordem em que acontecem, cada
   acionamento e o motivo dele:
     - regra local da ESP32 (borda): a medida contra o limite da AgriGreenhouse;
     - gêmeo digital: a previsão que o levou a mandar o comando pelo Orion;
     - proteção da caixa, dia e noite, previsões, anomalias e o resumo do dia.
   Liga sozinho quando o /api/estado responde modo = "tudo" (o modo que a ESP32
   simulada diz estar valendo), ou com ?tudo no endereço. O mesmo arquivo serve às versões 3D e SVG:
   cada página só chama narrar(estado) a cada leitura do /api/estado.
   ============================================================================= */
(function () {
  'use strict';

  const NOITE_LUX = 500;          // abaixo disso é noite (NOITE_LUX da ESP32)
  const CAIXA_RETOMA = 150;       // a ESP32 libera a bomba quando a caixa volta a este nível
  const BOIA_LPM = 3;             // reposição da boia, da rede
  const MIN_POR_MEDIDA = 6;       // cada medida vale 6 min simulados (dia de 20 min, PERIODO_LUZ = 1200)
  const PADRAO = {                // os limites da AgriGreenhouse:001, se o Orion ainda não respondeu
    fanOnTemperature: 24, fanOffTemperature: 22, irrigationOnSoilMoisture: 30, irrigationOffSoilMoisture: 45,
    lampOnOutdoorIlluminance: 15000, lampOffOutdoorIlluminance: 20000,
    mistOnVaporPressureDeficit: 1.25, mistOffVaporPressureDeficit: 0.95, irrigationMinTankVolume: 100,
  };
  const QUEM = {                  // o selo colorido: quem agiu
    tour: ['Modo tudo', '#5794F2'],
    sensor: ['Sensores', '#9aa4b2'],
    borda: ['ESP32 · regra local', '#73BF69'],
    protecao: ['ESP32 · proteção', '#FF9830'],
    gemeo: ['Gêmeo digital · comando pelo Orion', '#B877D9'],
    previsao: ['Gêmeo digital · previsão', '#B877D9'],
    comando: ['Comando pelo Orion', '#B877D9'],
    anomalia: ['Gêmeo digital · anomalia', '#F2495C'],
    resumo: ['Resumo do dia', '#5794F2'],
  };

  const forcado = new URLSearchParams(location.search).has('tudo');
  let ativo = false, inicioServidor = null, raiz = null;
  let fila = [], atual = null, trocaEm = 0, passados = [];
  let ant = null, instanteAnt = null, deltas = [], nascer = null, dias = 0;
  let relogio = null;             // {partida (ms), hora, dia_s}: o relógio simulado, da ESP32 (/api/estado)
  let pendente = {}, decisoesAnt = null, anomaliaAnt = '', bloqueada = false, previsaoContada = false;
  let caixaAntes = null, vazoes = [], vezes = {}, conta = {}, comandosGemeo = 0, anomalias = 0, confirmados0 = 0;

  const num = (x, c = 1) => x == null ? '—'
    : Number(x).toLocaleString('pt-BR', { minimumFractionDigits: c, maximumFractionDigits: c });
  const virgula = (s) => String(s).replace(/(\d)\.(\d)/g, '$1,$2');
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const mediana = (v) => { const s = [...v].sort((a, b) => a - b); return s.length ? s[Math.floor(s.length / 2)] : null; };

  // --- a faixa ------------------------------------------------------------------------
  const CSS = `
  #narrador { position: fixed; z-index: 6; top: 12px; left: 50%; transform: translateX(-50%);
    width: clamp(420px, calc(100vw - 880px), 690px); box-sizing: border-box; padding: 11px 16px 10px;
    background: rgba(17, 18, 23, 0.95); color: #e6e9ee; border: 1px solid #2a2e35; border-top: 4px solid var(--cor);
    border-radius: 12px; box-shadow: 0 6px 24px rgba(0, 0, 0, 0.45);
    font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Liberation Sans", sans-serif; }
  #narrador .n-topo { display: flex; align-items: center; gap: 8px; font-size: 11.5px; color: #9aa4b2; }
  #narrador .n-selo { font-weight: 650; padding: 1px 8px; border-radius: 9px; color: #121418; background: var(--cor); }
  #narrador .n-hora { margin-left: auto; font-variant-numeric: tabular-nums; }
  #narrador h3 { margin: 6px 0 3px; font-size: 18px; font-weight: 700; line-height: 1.25; }
  #narrador .n-texto { margin: 0; font-size: 13.5px; line-height: 1.45; color: #d3d9e2; }
  #narrador .n-barra { height: 3px; margin-top: 8px; background: #2a2e35; border-radius: 2px; overflow: hidden; }
  #narrador .n-barra i { display: block; height: 100%; width: 0; background: var(--cor); }
  #narrador .n-antes { margin-top: 6px; font-size: 11.5px; line-height: 1.55; color: #8a93a0; }
  #narrador .n-antes div { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }`;

  function montar() {
    if (raiz) { raiz.style.display = ''; return; }
    const estilo = document.createElement('style');
    estilo.textContent = CSS;
    document.head.appendChild(estilo);
    raiz = document.createElement('div');
    raiz.id = 'narrador';
    raiz.style.setProperty('--cor', QUEM.tour[1]);
    document.body.appendChild(raiz);
  }

  function mostrar(m, dur) {
    atual = m;
    trocaEm = Date.now() + dur;
    const [quem, cor] = QUEM[m.quem];
    raiz.style.setProperty('--cor', cor);
    raiz.innerHTML =
      `<div class="n-topo"><span class="n-selo">${esc(quem)}</span><span class="n-fila"></span>` +
      `<span class="n-hora">${esc(m.hora)}</span></div>` +
      `<h3>${m.icone} ${esc(m.titulo)}</h3><p class="n-texto">${esc(m.texto)}</p>` +
      `<div class="n-barra"><i></i></div>` +
      `<div class="n-antes">${passados.map((p) =>
        `<div>${esc(p.hora ? p.hora + ' · ' : '')}${p.icone} ${esc(p.titulo)} · ${esc(QUEM[p.quem][0])}</div>`).join('')}</div>`;
    const barra = raiz.querySelector('.n-barra i');
    barra.getBoundingClientRect();                       // começa do zero e enche no tempo da mensagem
    barra.style.transition = `width ${dur}ms linear`;
    requestAnimationFrame(() => { barra.style.width = '100%'; });
  }

  function tique() {
    if (!ativo || !fila.length || Date.now() < trocaEm) return;
    if (atual) passados = [atual, ...passados].slice(0, 2);
    const m = fila.shift();
    // com fila, encurta: a faixa não pode ficar muito atrás da cena
    mostrar(m, m.quem === 'tour' ? m.dur : fila.length >= 4 ? 3500 : fila.length >= 2 ? Math.min(m.dur, 5500) : m.dur);
    const f = raiz.querySelector('.n-fila');
    if (f) f.textContent = fila.length ? `+${fila.length} na fila` : '';
  }
  setInterval(tique, 250);

  function horaSim(instante) {
    let min;
    if (relogio && instante >= relogio.partida) {            // a hora da partida + o tempo desde ela
      min = relogio.hora * 60 + (instante - relogio.partida) / 1000 / relogio.dia_s * 1440;
    } else if (nascer != null) {                              // sem a ESP32 simulada: conta desde o nascer do sol
      min = 360 + Math.round((instante - nascer) / (mediana(deltas) || 1)) * MIN_POR_MEDIDA + (dias - 1) * 1440;
    } else {
      return '';
    }
    const dia = Math.floor(min / 1440) + 1, m = Math.floor(min) % 1440, p = (x) => String(x).padStart(2, '0');
    return `${dia > 1 ? `dia ${dia} · ` : ''}${p(Math.floor(m / 60))}:${p(m % 60)} simulado`;
  }

  function dizer(quem, icone, titulo, texto, instante, dur = 8000) {
    fila.push({ quem, icone, titulo, texto, hora: instante == null ? '' : horaSim(instante), dur });
  }

  // a 1ª vez de cada evento vem completa; as repetições, curtas e rápidas
  function evento(chave, quem, icone, titulo, texto, curto, instante) {
    vezes[chave] = (vezes[chave] || 0) + 1;
    if (vezes[chave] > 1 && curto) dizer(quem, icone, `${titulo} de novo`, curto, instante, 4500);
    else dizer(quem, icone, titulo, texto, instante);
  }

  function ligar(estado) {
    ativo = true;
    inicioServidor = estado.inicio || null;
    fila = []; atual = null; trocaEm = 0; passados = [];
    ant = null; instanteAnt = null; deltas = []; nascer = null; dias = 0;
    pendente = {}; decisoesAnt = null; anomaliaAnt = ''; bloqueada = false; previsaoContada = false;
    caixaAntes = null; vazoes = []; vezes = {}; conta = { lamp: 0, pump: 0, fan: 0, mist: 0 }; comandosGemeo = 0; anomalias = 0; confirmados0 = 0;
    montar();
    dizer('tour', '🎬', 'Modo tudo: um dia inteiro da estufa em poucos minutos',
      `A simulação anda acelerada e cada medida da ESP32 vale ${MIN_POR_MEDIDA} min. Esta faixa conta, um por um e na ` +
      'ordem em que acontecem, cada acionamento e o motivo dele.', null, 9000);
    dizer('tour', '🧭', 'Quem decide',
      'A regra local da ESP32 (na borda) liga e desliga cada relé quando a medida sai da faixa da AgriGreenhouse. ' +
      'O gêmeo digital prevê a próxima hora e manda comandos pelo Orion antes de a faixa estourar. O selo colorido diz quem agiu.',
      null, 9000);
  }

  function desligar() {
    ativo = false;
    if (raiz) raiz.style.display = 'none';
  }

  // --- o gêmeo: decisões, previsão e anomalias ------------------------------------------
  function observarGemeo(g, instante) {
    if (!g) return;
    if (g.decisionsCount != null) {
      if (decisoesAnt != null && g.decisionsCount > decisoesAnt && g.lastDecision) {
        const [cmd, ...resto] = String(g.lastDecision).split(': ');
        pendente[cmd.replace(/On$|Off$/, '')] = { motivo: resto.join(': '), instante };
        comandosGemeo += g.decisionsCount - decisoesAnt;
      }
      decisoesAnt = g.decisionsCount;
    }
    if (!previsaoContada && g.forecastMae1h != null && g.temperatureForecast1h != null) {
      previsaoContada = true;
      const irriga = g.hoursToIrrigation == null ? ''
        : g.hoursToIrrigation === 0 ? ' A aspersão está ligada agora.'
        : ` A próxima irrigação deve vir em ${num(g.hoursToIrrigation)} h e levar ${num(g.nextIrrigationWater, 0)} L da caixa.`;
      dizer('previsao', '🔮', 'O gêmeo já prevê e confere as próprias previsões',
        `Daqui a 1 h, ${num(g.temperatureForecast1h)} ± ${num(g.temperatureForecast1hUncertainty)} °C. Cada previsão é ` +
        `comparada com a medida 1 h depois: até agora ele erra, em média, ${num(g.forecastMae1h, 2)} °C.${irriga}`, instante);
    }
    const a = g.anomaly && g.anomaly !== 'nenhuma' ? String(g.anomaly) : '';
    const chave = a.replace(/[\d.,]+/g, '#');                // "por 3 medidas" e "por 4 medidas" são a mesma
    if (a && chave !== anomaliaAnt) {
      anomalias += 1;
      dizer('anomalia', '⚠️', 'Anomalia detectada pelo gêmeo',
        `${virgula(a)}. O gêmeo compara cada medida com o que o modelo esperava; quando a diferença passa do normal, ele avisa.`,
        instante, 9000);
    }
    anomaliaAnt = chave;
  }

  // quem ligou: o gêmeo (decisão recente para este atuador), a regra local ou um comando avulso
  function quemLigou(atuador, instante, regraLigaria) {
    const p = pendente[atuador];
    delete pendente[atuador];
    const nominal = mediana(deltas) || 1000;
    if (p && instante - p.instante <= 5 * nominal) return { gemeo: true, motivo: virgula(p.motivo) };
    return { gemeo: false, avulso: !regraLigaria };
  }

  // --- uma medida nova -------------------------------------------------------------------
  function medida(no, e, g, instante) {
    const s = {
      t: no.temperature, m: no.soilMoisture, v: no.vaporPressureDeficit, fora: no.outdoorIlluminance || 0,
      cx: no.tankWaterVolume, q: no.waterFlow || 0,
      fan: no.fanState === 'ON', pump: no.pumpState === 'ON', lamp: no.lampState === 'ON', mist: no.mistState === 'ON',
    };
    const minCx = e.irrigationMinTankVolume;
    if (!ant) {                                            // o ponto de partida
      const ligados = [['lamp', 'lâmpadas'], ['pump', 'aspersão'], ['fan', 'ventiladores'], ['mist', 'névoa']]
        .filter(([k]) => s[k]).map(([, n]) => n);
      dizer('sensor', '🌡️', 'Ponto de partida',
        `${s.fora < NOITE_LUX ? 'Noite' : 'Dia'}, ${ligados.length ? 'ligados: ' + ligados.join(', ') : 'tudo desligado'}. ` +
        `Ar a ${num(s.t)} °C (os ventiladores ligam a ${num(e.fanOnTemperature, 0)} °C), solo com ${num(s.m)} % (a aspersão ` +
        `liga abaixo de ${num(e.irrigationOnSoilMoisture, 0)} %), VPD ${num(s.v, 2)} kPa e caixa com ${num(s.cx, 0)} L.`,
        instante, 9000);
      if (s.cx < minCx) {
        bloqueada = true;
        dizer('protecao', '🛑', 'Bomba bloqueada: a caixa está quase vazia',
          `A caixa tem ${num(s.cx, 0)} L, abaixo do mínimo de ${num(minCx, 0)} L: a ESP32 bloqueia a bomba para ela não rodar ` +
          `a seco, mesmo que o solo peça água. A boia repõe ${BOIA_LPM} L/min da rede.`, instante, 8000);
      }
      if (s.pump) { caixaAntes = s.cx; vazoes = []; }
      confirmados0 = g.commandsConfirmed || 0;
      ant = s;
      return;
    }

    // dia e noite
    if (ant.fora < NOITE_LUX && s.fora >= NOITE_LUX) {
      if (dias >= 1) {
        dizer('resumo', '📊', 'Um dia completo',
          `Neste dia simulado: lâmpadas ${conta.lamp}x, aspersão ${conta.pump}x, ventiladores ${conta.fan}x e névoa ` +
          `${conta.mist}x. O gêmeo mandou ${comandosGemeo} comandos (${num((g.commandsConfirmed || 0) - confirmados0, 0)} confirmados pelo estado ` +
          `da ESP32) e ${anomalias ? `acusou ${anomalias} anomalia(s)` : 'não viu anomalia'}. A previsão de 1 h errou, em ` +
          `média, ${num(g.forecastMae1h, 2)} °C. Daqui em diante o ciclo se repete.`, instante, 12000);
        conta = { lamp: 0, pump: 0, fan: 0, mist: 0 }; comandosGemeo = 0; anomalias = 0;
        confirmados0 = g.commandsConfirmed || 0;
      }
      dias += 1;
      nascer = instante;
      evento('nascer', 'sensor', '🌅', 'Amanheceu',
        `O BH1750 do teto passou de ${NOITE_LUX} lx: o dia começou. A luz de fora decide as lâmpadas, e o sol começa a ` +
        'esquentar a estufa e a secar o solo.', 'O BH1750 do teto passou de 500 lx.', instante);
    } else if (ant.fora >= NOITE_LUX && s.fora < NOITE_LUX) {
      evento('por', 'sensor', '🌙', 'Anoiteceu',
        `A luz lá fora caiu abaixo de ${NOITE_LUX} lx. Sem sol, a estufa esfria devagar: com tudo fechado, τ = 39 min.`,
        'A luz lá fora caiu abaixo de 500 lx.', instante);
    }

    // proteção da caixa
    if (!bloqueada && s.cx < minCx) {
      bloqueada = true;
      evento('bloq', 'protecao', '🛑', 'Bomba bloqueada',
        `A caixa tem ${num(s.cx, 0)} L, abaixo do mínimo de ${num(minCx, 0)} L: a ESP32 bloqueia a bomba para ela não rodar ` +
        `a seco, mesmo que o solo peça água. A boia repõe ${BOIA_LPM} L/min.`, `Caixa com ${num(s.cx, 0)} L.`, instante);
    } else if (bloqueada && s.cx >= CAIXA_RETOMA) {
      bloqueada = false;
      evento('libera', 'protecao', '✅', 'Bomba liberada',
        `A boia encheu a caixa até ${num(s.cx, 0)} L (a partir de ${CAIXA_RETOMA} L): a ESP32 libera a bomba. A folga entre ` +
        `${num(minCx, 0)} e ${CAIXA_RETOMA} L evita bloquear e liberar a cada medida.`, `Caixa com ${num(s.cx, 0)} L.`, instante);
    }

    // os relés, na ordem em que a cena muda
    if (s.lamp !== ant.lamp) {
      const klx = num(s.fora / 1000);
      if (s.lamp) {
        conta.lamp += 1;
        evento('lamp1', 'borda', '💡', 'Lâmpadas acesas',
          `A luz lá fora está em ${klx} klx (as lâmpadas acendem a ${num(e.lampOnOutdoorIlluminance / 1000, 0)} klx ou menos): ` +
          'sol fraco. A ESP32 ' +
          'acende as lâmpadas LED (2.000 W) para completar a luz do dia da alface (DLI de 14 a 18 mol/m²/dia).',
          `Sol fraco: ${klx} klx lá fora, abaixo de ${num(e.lampOnOutdoorIlluminance / 1000, 0)} klx.`, instante);
      } else if (s.fora < NOITE_LUX) {
        evento('lamp0n', 'borda', '💡', 'Lâmpadas apagadas',
          `Anoiteceu (menos de ${NOITE_LUX} lx lá fora): à noite a ESP32 deixa as lâmpadas desligadas.`,
          'Anoiteceu: à noite as lâmpadas ficam desligadas.', instante);
      } else {
        evento('lamp0', 'borda', '💡', 'Lâmpadas apagadas',
          `O sol ficou forte: ${klx} klx lá fora (apagam a partir de ${num(e.lampOffOutdoorIlluminance / 1000, 0)} klx). A ESP32 apaga ` +
          'as lâmpadas: o sol basta.', `Sol forte: ${klx} klx lá fora.`, instante);
      }
    }

    if (s.pump !== ant.pump) {
      if (s.pump) {
        conta.pump += 1;
        caixaAntes = ant.cx; vazoes = [];
        const q = quemLigou('pump', instante, s.m <= e.irrigationOnSoilMoisture + 3);
        if (q.gemeo) {
          evento('pumpG', 'gemeo', '💧', 'Aspersão ligada pelo gêmeo',
            `O gêmeo ${q.motivo}. O solo está em ${num(s.m)} %, ainda acima dos ${num(e.irrigationOnSoilMoisture, 0)} % da ` +
            'regra local: ele mandou pumpOn pelo Orion (IoT Agent → MQTT), e a ESP32 ligou a bomba (750 W, 12 aspersores).',
            `O gêmeo ${q.motivo}.`, instante);
        } else if (q.avulso) {
          evento('pumpC', 'comando', '💧', 'Aspersão ligada por comando',
            `O solo está em ${num(s.m)} %, acima dos ${num(e.irrigationOnSoilMoisture, 0)} % da regra local: quem ligou foi um ` +
            'comando pelo Orion, não a ESP32.', null, instante);
        } else {
          evento('pumpB', 'borda', '💧', 'Aspersão ligada',
            (s.m <= e.irrigationOnSoilMoisture
              ? `O solo secou para ${num(s.m)} % (a ESP32 liga a ${num(e.irrigationOnSoilMoisture, 0)} % ou menos): ela liga a bomba `
              : `O solo chegou a ${num(e.irrigationOnSoilMoisture, 0)} % e a ESP32 ligou a bomba; a terra já está em ${num(s.m)} % `) +
            '(750 W, 12 aspersores).',
            `Solo em ${num(s.m)} %, abaixo de ${num(e.irrigationOnSoilMoisture, 0)} %.`, instante);
        }
      } else if (s.cx < minCx) {
        evento('pump0c', 'protecao', '💧', 'Aspersão desligada: caixa no mínimo',
          `A caixa chegou a ${num(s.cx, 0)} L, abaixo do mínimo: a ESP32 desliga a bomba para ela não rodar a seco.`,
          null, instante);
      } else {
        evento('pump0', 'borda', '💧', 'Aspersão desligada',
          `O solo chegou a ${num(Math.max(s.m, e.irrigationOffSoilMoisture))} % (a ESP32 desliga a partir de ` +
          `${num(e.irrigationOffSoilMoisture, 0)} %). A caixa foi ` +
          `de ${num(caixaAntes, 0)} para ${num(s.cx, 0)} L` + (vazoes.length ? ` (vazão medida ~${num(vazoes.reduce((a, b) => a + b) / vazoes.length)} L/min)` : '') +
          `, e a boia repõe ${BOIA_LPM} L/min.`,
          `Solo em ${num(s.m)} %; a caixa foi de ${num(caixaAntes, 0)} para ${num(s.cx, 0)} L.`, instante);
      }
    }
    if (s.pump && s.q > 0) vazoes.push(s.q);

    if (s.fan !== ant.fan) {
      if (s.fan) {
        conta.fan += 1;
        const q = quemLigou('fan', instante, s.t >= e.fanOnTemperature - 1);
        if (q.gemeo) {
          evento('fanG', 'gemeo', '🌀', 'Ventiladores ligados pelo gêmeo',
            `O gêmeo ${q.motivo}. O ar está em ${num(s.t)} °C (a ESP32 sozinha só liga a partir de ` +
            `${num(e.fanOnTemperature, 0)} °C): ele mandou fanOn pelo Orion, e a ESP32 ligou o par: o da frente puxa o ar de fora e o do fundo joga o ar quente e úmido para fora.`, `O gêmeo ${q.motivo}.`, instante);
        } else if (q.avulso) {
          evento('fanC', 'comando', '🌀', 'Ventiladores ligados por comando',
            `O ar está em ${num(s.t)} °C, abaixo de ${num(e.fanOnTemperature, 0)} °C: quem ligou foi um comando pelo Orion, ` +
            'não a regra local.', null, instante);
        } else {
          evento('fanB', 'borda', '🌀', 'Ventiladores ligados',
            (s.t >= e.fanOnTemperature
              ? `O ar chegou a ${num(s.t)} °C (a ESP32 liga a partir de ${num(e.fanOnTemperature, 0)} °C): a regra local liga os `
              : `O ar passou de ${num(e.fanOnTemperature, 0)} °C (agora ${num(s.t)} °C): a regra local da ESP32 ligou os `) +
            'dois ventiladores, no mesmo relé: o da frente puxa o ar de fora e o do fundo joga o ar quente e úmido para fora.', `Ar a ${num(s.t)} °C.`, instante);
        }
      } else {
        evento('fan0', 'borda', '🌀', 'Ventiladores desligados',
          (s.t <= e.fanOffTemperature
            ? `O ar esfriou para ${num(s.t)} °C (a ESP32 desliga a ${num(e.fanOffTemperature, 0)} °C ou menos). Os `
            : `O ar esfriou até ${num(e.fanOffTemperature, 0)} °C e a ESP32 desligou (agora ${num(s.t)} °C). Os `) +
          `${num(e.fanOnTemperature - e.fanOffTemperature, 0)} °C entre ligar e desligar (a histerese) evitam o liga-desliga.`,
          `Ar a ${num(s.t)} °C.`, instante);
      }
    }

    if (s.mist !== ant.mist) {
      if (s.mist) {
        conta.mist += 1;
        const q = quemLigou('mist', instante, s.v >= e.mistOnVaporPressureDeficit - 0.2);
        if (q.gemeo) {
          evento('mistG', 'gemeo', '🌫️', 'Névoa ligada pelo gêmeo',
            `O gêmeo ${q.motivo}. O VPD está em ${num(s.v, 2)} kPa, abaixo dos ${num(e.mistOnVaporPressureDeficit, 2)} kPa ` +
            'da regra local: ele mandou mistOn pelo Orion, e a ESP32 ligou os 10 bicos.', `O gêmeo ${q.motivo}.`, instante);
        } else if (q.avulso) {
          evento('mistC', 'comando', '🌫️', 'Névoa ligada por comando',
            `O VPD está em ${num(s.v, 2)} kPa, abaixo de ${num(e.mistOnVaporPressureDeficit, 2)} kPa: quem ligou foi um ` +
            'comando pelo Orion, não a regra local.', null, instante);
        } else {
          evento('mistB', 'borda', '🌫️', 'Névoa ligada',
            (s.v >= e.mistOnVaporPressureDeficit
              ? `O ar secou: VPD de ${num(s.v, 2)} kPa (a ESP32 liga a partir de ${num(e.mistOnVaporPressureDeficit, 2)} kPa). `
              : `O ar secou: o VPD passou de ${num(e.mistOnVaporPressureDeficit, 2)} kPa (agora ${num(s.v, 2)} kPa). `) +
            'Com o ar seco, a ' +
            'alface transpira demais; a ESP32 liga a névoa (10 bicos, 60 L/h), que umedece e esfria o ar.',
            `VPD de ${num(s.v, 2)} kPa.`, instante);
        }
      } else {
        evento('mist0', 'borda', '🌫️', 'Névoa desligada',
          (s.v <= e.mistOffVaporPressureDeficit
            ? `O VPD caiu para ${num(s.v, 2)} kPa (a ESP32 desliga a ${num(e.mistOffVaporPressureDeficit, 2)} kPa ou menos): o ar ` +
              'está úmido o bastante, e a névoa desliga.'
            : `O VPD caiu abaixo de ${num(e.mistOffVaporPressureDeficit, 2)} kPa e a ESP32 desligou a névoa; sem ela, o ar já ` +
              `voltou a ${num(s.v, 2)} kPa.`), `VPD de ${num(s.v, 2)} kPa.`, instante);
      }
    }
    ant = s;
  }

  // --- a cada leitura do /api/estado ----------------------------------------------------
  window.narrar = function (estado) {
    const querTudo = forcado || estado.modo === 'tudo';
    if (querTudo && (!ativo || (estado.inicio && estado.inicio !== inicioServidor))) ligar(estado);
    else if (!querTudo && ativo) desligar();
    if (!ativo) return;
    // só o que veio depois que o modo tudo começou: a ESP32 e o gêmeo recomeçam do zero
    const desde = estado.inicio ? Date.parse(estado.inicio) : 0;
    const no = estado.no, g = estado.gemeo;
    if (!no || !no.TimeInstant) return;
    const instante = Date.parse(no.TimeInstant);
    const sim = estado.simulacao;
    relogio = sim && sim.partida && sim.hora_partida != null && sim.dia_s
      ? { partida: Date.parse(sim.partida), hora: sim.hora_partida, dia_s: sim.dia_s } : null;
    if (instante < desde) return;
    if (g && Date.parse(g.TimeInstant) >= desde) observarGemeo(g, instante);   // decisão antes do relé
    if (instanteAnt != null && instante <= instanteAnt) return;
    if (instanteAnt != null) deltas = [...deltas, instante - instanteAnt].slice(-9);
    instanteAnt = instante;
    medida(no, Object.assign({}, PADRAO, estado.estufa || {}), estado.gemeo || {}, instante);
  };
})();
