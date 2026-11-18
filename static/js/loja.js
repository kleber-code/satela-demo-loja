/* Trilha & Co. — JS mínimo (progressivo): tema, menu, galeria, variações, frete, pagamento */
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  // tema claro/escuro
  var tema = $("[data-tema]");
  if (tema) tema.addEventListener("click", function () {
    var atual = document.documentElement.dataset.theme ||
      (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    var novo = atual === "dark" ? "light" : "dark";
    document.documentElement.dataset.theme = novo;
    try { localStorage.setItem("tema", novo); } catch (e) {}
  });

  // menu móvel
  var mb = $("[data-menu]");
  if (mb) mb.addEventListener("click", function () {
    var m = $("#menu"); var ab = m.classList.toggle("aberto");
    mb.setAttribute("aria-expanded", ab ? "true" : "false");
  });

  // máscara de CEP
  function mascaraCep(el) {
    el.addEventListener("input", function () {
      var d = el.value.replace(/\D/g, "").slice(0, 8);
      el.value = d.length > 5 ? d.slice(0, 5) + "-" + d.slice(5) : d;
    });
  }
  $$("[data-cep]").forEach(mascaraCep);

  // quantidade +/-
  $$("[data-qtd]").forEach(function (w) {
    var inp = $("input", w);
    $$("button", w).forEach(function (b) {
      b.addEventListener("click", function () {
        var v = (parseInt(inp.value, 10) || 1) + parseInt(b.dataset.passo, 10);
        var max = parseInt(inp.max, 10) || 10;
        inp.value = Math.max(1, Math.min(v, max));
      });
    });
  });

  // ---- página de produto: variações com estoque
  var dados = $("#variacoes-data");
  if (dados) {
    var vars = JSON.parse(dados.textContent);
    var form = $("#form-compra"), hid = $("#variacao-id"), info = $("#estoque-info"), btn = $("#btn-add"), btn2 = $("#btn-agora");
    var img = $("#img-principal"), slug = img.dataset.slug, idx = 0;
    var cor = ($("input[name=cor]:checked") || {}).value || "";
    var tam = ($("input[name=tamanho]:checked") || {}).value || "";
    var qtd = $("#qtd-input");
    var hexDe = function (c) { var v = vars.find(function (x) { return x.cor === c; }); return v ? v.hex : ""; };
    var url = function (i, c) { return "/img/p/" + slug + ".svg?i=" + i + (c ? "&c=" + hexDe(c).replace("#", "") : ""); };
    function achar() { return vars.find(function (v) { return v.cor === cor && v.tamanho === tam; }); }
    function atualizar() {
      $$("input[name=tamanho]").forEach(function (t) {
        var v = vars.find(function (x) { return x.cor === cor && x.tamanho === t.value; });
        t.disabled = !v || v.estoque <= 0;
        if (t.disabled && t.checked) { t.checked = false; tam = ""; }
      });
      var v = achar();
      var temTam = $$("input[name=tamanho]").length > 0;
      info.className = "estoque-info";
      if (temTam && !tam) { info.textContent = "Escolha um tamanho."; v = null; }
      else if (!v || v.estoque <= 0) { info.textContent = "Indisponível nesta combinação."; info.classList.add("zero"); v = null; }
      else if (v.estoque <= 3) { info.textContent = "Últimas " + v.estoque + " unidades!"; info.classList.add("baixo"); }
      else { info.textContent = "Em estoque (" + v.estoque + " disponíveis)."; }
      hid.value = v ? v.id : "";
      btn.disabled = btn2.disabled = !v;
      if (v) { qtd.max = Math.min(v.estoque, 10); if (+qtd.value > +qtd.max) qtd.value = qtd.max; }
      img.src = url(idx, cor);
      $$(".miniaturas img").forEach(function (m, i) { m.src = url(i, cor); });
    }
    $$("input[name=cor]").forEach(function (r) { r.addEventListener("change", function () { cor = r.value; atualizar(); }); });
    $$("input[name=tamanho]").forEach(function (r) { r.addEventListener("change", function () { tam = r.value; atualizar(); }); });
    $$(".miniaturas button").forEach(function (b, i) {
      b.addEventListener("click", function () {
        idx = i; img.src = url(i, cor);
        $$(".miniaturas button").forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      });
    });
    form.addEventListener("submit", function (e) { if (!hid.value) { e.preventDefault(); info.focus && info.focus(); } });
    atualizar();
  }

  // ---- cálculo de frete (produto / entrega)
  function fmtOpcoes(j) {
    return j.opcoes.map(function (o) {
      return "<li><span>" + o.nome + " — até " + o.prazo + " dias úteis</span><strong>" + o.valor_fmt + "</strong></li>";
    }).join("");
  }
  var ff = $("#frete-form");
  if (ff) ff.addEventListener("submit", function (e) {
    e.preventDefault();
    var res = $("#frete-res"); var cep = $("input", ff).value;
    res.textContent = "Calculando…";
    fetch(ff.action + "?cep=" + encodeURIComponent(cep) + "&subtotal=" + (ff.dataset.subtotal || "0"), { headers: { Accept: "application/json" } })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (x) {
        if (!x.ok) { res.textContent = x.j.erro || "Não foi possível calcular."; return; }
        res.innerHTML = "<p class='muted small'>" + x.j.regiao + " · valores simulados</p><ul class='lista-limpa'>" + fmtOpcoes(x.j) + "</ul>";
      }).catch(function () { res.textContent = "Erro ao calcular o frete."; });
  });

  var cepEntrega = $("#id_cep");
  if (cepEntrega && $("[data-frete-preco]")) {
    var tick;
    var atualizarFrete = function () {
      var d = cepEntrega.value.replace(/\D/g, "");
      if (d.length !== 8) return;
      fetch("/frete/calcular/?carrinho=1&cep=" + d).then(function (r) { return r.json(); }).then(function (j) {
        (j.opcoes || []).forEach(function (o) {
          var el = $("[data-frete-preco=" + o.codigo + "]"); if (el) el.textContent = o.valor_fmt;
          var pz = $("[data-frete-prazo=" + o.codigo + "]"); if (pz) pz.textContent = "até " + o.prazo + " dias úteis";
        });
      });
    };
    cepEntrega.addEventListener("input", function () { clearTimeout(tick); tick = setTimeout(atualizarFrete, 300); });
  }

  // ---- pagamento: alterna painéis
  var metodos = $$("input[name=metodo]");
  if (metodos.length) {
    var mostrar = function () {
      var v = ($("input[name=metodo]:checked") || {}).value;
      $$("[data-painel]").forEach(function (p) { p.classList.toggle("hide", p.dataset.painel !== v); });
    };
    metodos.forEach(function (m) { m.addEventListener("change", mostrar); });
    mostrar();
    var num = $("#id_cartao_numero");
    if (num) num.addEventListener("input", function () {
      var d = num.value.replace(/\D/g, "").slice(0, 19);
      num.value = d.replace(/(.{4})/g, "$1 ").trim();
    });
    var val = $("#id_cartao_validade");
    if (val) val.addEventListener("input", function () {
      var d = val.value.replace(/\D/g, "").slice(0, 4);
      val.value = d.length > 2 ? d.slice(0, 2) + "/" + d.slice(2) : d;
    });
    $$("[data-preencher]").forEach(function (b) {
      b.addEventListener("click", function () {
        $("#id_cartao_numero").value = b.dataset.preencher;
        $("#id_cartao_nome").value = $("#id_cartao_nome").value || "CLIENTE TESTE";
        $("#id_cartao_validade").value = "12/30"; $("#id_cartao_cvv").value = "123";
        $("input[name=metodo][value=cartao]").checked = true; mostrar();
      });
    });
  }

  // copiar código
  $$("[data-copiar]").forEach(function (b) {
    b.addEventListener("click", function () {
      var t = $(b.dataset.copiar).textContent.trim();
      if (navigator.clipboard) navigator.clipboard.writeText(t).then(function () { b.textContent = "Copiado!"; });
    });
  });
})();

// confirmações simples em ações destrutivas
document.addEventListener("click", function (e) {
  var b = e.target.closest("[data-confirma]");
  if (b && !confirm("Tem certeza?")) e.preventDefault();
});

// filtros: abertos por padrão em telas largas
(function () {
  var f = document.querySelector("details.filtros");
  if (f && window.matchMedia("(min-width: 900px)").matches) f.open = true;
})();
