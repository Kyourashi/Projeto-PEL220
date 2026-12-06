/* =============================================================================
   PEL220 · Estufa: o seletor de MODO DA SIMULAÇÃO (canto de baixo, à esquerda)
   -----------------------------------------------------------------------------
   Quatro botões: Normal, Demonstração, Caixa baixa e Tudo narrado. O clique faz
   POST /api/modo no servidor da página (estufa-3d), que pede o modo à ESP32
   SIMULADA (porta de controle interna) e recomeça o gêmeo do zero. O histórico
   no MySQL fica. A placa real não tem esse controle: com ela, o seletor some.
   O mesmo arquivo serve às versões 3D e SVG: cada página chama modos(estado)
   a cada leitura do /api/estado.
   ============================================================================= */
(function () {
  'use strict';

  const MODOS = [
    ['normal', 'Normal', 'Tempo normal: um dia simulado em 20 min, uma medida a cada 5 s (6 min simulados).'],
    ['demo', 'Demonstração', '8x mais rápido: um dia em 150 s. O solo começa em 31 %, então a aspersão liga logo.'],
    ['caixa', 'Caixa baixa', '8x com a caixa em 40 L: a ESP32 bloqueia a bomba (não roda a seco) até a boia chegar a 150 L.'],
    ['tudo', 'Tudo narrado', 'Um dia inteiro (4x, ~6 min) contado na faixa do alto: cada acionamento, o motivo e quem agiu. ' +
      'A introdução vem primeiro; a ESP32 liga 20 s depois, às 2 h da manhã.'],
  ];
  const NOME = Object.fromEntries(MODOS.map(([id, nome]) => [id, nome]));

  const CSS = `
  #modos { position: fixed; z-index: 4; left: 12px; bottom: 12px; width: 480px; box-sizing: border-box;
    padding: 10px 13px; background: rgba(17, 18, 23, 0.9); color: #e6e9ee; border-radius: 10px;
    box-shadow: 0 4px 18px rgba(0, 0, 0, 0.35); font-size: 12.5px; line-height: 1.4;
    font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Liberation Sans", sans-serif; }
  #modos h2 { margin: 0 0 7px; font-size: 14px; font-weight: 650; display: flex; align-items: center; gap: 8px; }
  #modos h2 span { margin-left: auto; font-size: 11.5px; font-weight: 500; color: #9aa4b2; }
  #modos .m-botoes { display: flex; gap: 6px; }
  #modos button { flex: 1; padding: 6px 4px; border-radius: 7px; border: 1px solid #3a3f47; background: #23262d;
    color: #c9d1dc; font: inherit; font-weight: 600; cursor: pointer; }
  #modos button:hover { border-color: #5794F2; color: #fff; }
  #modos button.ativo { background: #1f4d2b; border-color: #2f7a42; color: #9fe3a7; }
  #modos button:disabled { opacity: 0.55; cursor: wait; }
  #modos .m-desc { margin: 7px 0 0; color: #b9c2cf; min-height: 34px; }
  #modos .m-aviso { margin: 4px 0 0; font-size: 11.5px; color: #8a93a0; }
  #modos .m-aviso.erro { color: #ffb3bd; }`;

  let raiz = null, atual = null, ocupado = false, sobre = null, aviso = '';

  function montar() {
    const estilo = document.createElement('style');
    estilo.textContent = CSS;
    document.head.appendChild(estilo);
    raiz = document.createElement('div');
    raiz.id = 'modos';
    raiz.innerHTML =
      '<h2>Modo da simulação <span></span></h2>' +
      `<div class="m-botoes">${MODOS.map(([id, nome]) => `<button type="button" data-modo="${id}">${nome}</button>`).join('')}</div>` +
      '<p class="m-desc"></p><p class="m-aviso"></p>';
    document.body.appendChild(raiz);
    raiz.querySelectorAll('button').forEach((b) => {
      b.addEventListener('click', () => trocar(b.dataset.modo));
      b.addEventListener('mouseenter', () => { sobre = b.dataset.modo; desenhar(); });
      b.addEventListener('mouseleave', () => { sobre = null; desenhar(); });
    });
  }

  function desenhar(sim) {
    if (!raiz) return;
    raiz.querySelectorAll('button').forEach((b) => {
      b.classList.toggle('ativo', b.dataset.modo === atual);
      b.disabled = ocupado;
    });
    const mostrado = sobre || atual;
    const desc = MODOS.find(([id]) => id === mostrado);
    raiz.querySelector('.m-desc').textContent = desc ? desc[2] : '';
    if (sim) {
      raiz.querySelector('h2 span').textContent = sim.religando ? 'religando a ESP32…'
        : `${Number(sim.aceleracao).toLocaleString('pt-BR')}x · um dia em ${Math.round(sim.dia_s)} s`;
    }
    const a = raiz.querySelector('.m-aviso');
    a.textContent = aviso || 'Trocar o modo recomeça a ESP32 simulada e o gêmeo do zero; o histórico no MySQL fica.';
    a.classList.toggle('erro', aviso.startsWith('Erro'));
  }

  async function trocar(modo) {
    if (ocupado) return;
    ocupado = true;
    aviso = `Trocando para ${NOME[modo]}…`;
    desenhar();
    try {
      const r = await fetch('api/modo', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                          body: JSON.stringify({ modo }) });
      const corpo = await r.json();
      if (!r.ok) throw new Error(corpo.erro || `HTTP ${r.status}`);
      atual = modo;
      aviso = modo === 'tudo' ? 'Tudo narrado: a introdução começou na faixa do alto; a ESP32 liga em 20 s.'
        : `${NOME[modo]}: a ESP32 recomeçou${corpo.gemeo && corpo.gemeo.ok ? ', e o gêmeo também' : ''}.`;
    } catch (erro) {
      aviso = `Erro: ${erro.message}`;
    }
    ocupado = false;
    desenhar();
    setTimeout(() => { aviso = ''; desenhar(); }, 8000);
  }

  // a cada leitura do /api/estado: mostra o modo que a ESP32 simulada diz estar valendo
  window.modos = function (estado) {
    if (!estado.simulacao) {                              // sem o controle (placa real ou pilha antiga): some
      if (raiz) raiz.style.display = 'none';
      return;
    }
    if (!raiz) montar();
    raiz.style.display = '';
    if (!ocupado) atual = estado.simulacao.modo;
    desenhar(estado.simulacao);
  };
})();
