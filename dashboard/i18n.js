/* Bilingual UI (en / zh) for the LLM Capability Atlas.
 *
 * Two mechanisms, deliberately separated:
 *   - static markup carries data-en / data-zh (see index.html) — no dictionary needed
 *   - everything the JS renderers produce is translated in the DOM after render, by an
 *     exact-match dictionary plus a few regex rules for composed strings ("9 benches",
 *     "#51 of 264", "ring scale 42–71", ...). The original English is remembered on the
 *     node, so switching back is lossless and re-renders are picked up by a MutationObserver.
 */
(function () {
  "use strict";

  var D = {
    "Efficient": "高效",
    "Frontier": "前沿旗舰",
    "Top open-weight": "顶级开源",
    "Small / local": "小型 / 本地",
    "Qwen family": "Qwen 系列",
    /* ---- chrome / sidebar */
    "Selected": "已选模型",
    "Presets": "预设组合",
    "All models": "全部模型",
    "nothing selected — pick a preset below or search the list": "尚未选择模型 — 点下方预设，或在列表中搜索",
    "no match": "无匹配结果",
    "Frontier": "前沿旗舰",
    "Efficient mid-tier": "高效中端",
    "Small / local": "小型 / 本地",
    "Top open-weight": "顶级开源",
    "Qwen family": "Qwen 系列",
    "Qwen4 era": "Qwen4 世代",
    "Absolute": "绝对值",
    "Window": "窗口放大",
    "Profile ±": "轮廓偏差",
    "0–100 capability, 50 = median model of the reference set.": "0–100 能力分，50 = 参照集的中位模型。",
    "one shared min–max zoom of every plotted value (labelled rings). Separates lines that sit on top of each other; ordering unchanged.":
      "对全部绘图数值做统一的最大-最小缩放（刻度已标注）。把互相重叠的线分开，排序不变。",
    "deviation from each model's own level, magnified 2.5×. Comparable shapes; the height of the ring means nothing.":
      "相对各自总体水平的偏差，放大 2.5 倍。只比较形状，环的高度没有意义。",
    "show estimated axes (dashed)": "显示推断维度（虚线）",
    "show 80% uncertainty band": "显示 80% 不确定带",
    "open": "开源",
    "specialist": "专精",
    "spec": "专精",
    "thin": "数据少",
    "thin data": "数据少",

    /* ---- radar */
    "ring scale": "环刻度",
    "deviation from each model's own level, ±8 pts fills the circle": "相对各自水平的偏差，±8 分填满整个圆",
    "absolute 0–100 · 50 = median model": "绝对值 0–100 · 50 = 中位模型",
    "level": "水平",
    "capability level": "能力水平",

    /* ---- dimension table */
    "Dimension": "维度",
    "spread": "极差",
    "Overall level": "总体水平",
    "general capability factor": "通用能力因子",
    "no image input": "不支持图像输入",
    "no video input": "不支持视频输入",
    "inferred": "推断",
    "● measured   ◐ partial (single family)   ○ inferred from other axes   ·   bracketed = 80% credible interval  ·  signed value = deviation from the model's own level (its profile)":
      "● 实测　◐ 部分实测（仅单一评测家族）　○ 由其他维度推断　·　方括号 = 80% 置信区间　·　正负号 = 相对自身水平的偏差（轮廓）",

    /* ---- table view */
    "Model": "模型",
    "Provider": "厂商",
    "Released": "发布时间",
    "Level": "水平",
    "Axes": "维度",
    "Benches": "基准数",
    "$/M out": "$/百万 输出",
    "Context": "上下文",
    "tok/s": "tok/s",
    "capability profile (K Rs M C SWE Ag Res Wk In LC V Vd Ml Cr)": "能力轮廓（知 推 数 码 软工 智 研 工 指 长 视 视 多 创）",
    "open weights only": "仅开放权重",
    "filter by name or provider": "按名称或厂商筛选",
    "level = general capability factor · dims = axes with direct evidence · click a row to add it to the radar":
      "level = 通用能力因子 · dims = 有直接证据的维度 · 点击行可加入雷达图",
    "capability profile": "能力轮廓",

    /* ---- correlations */
    "raw scores": "原始分数",
    "beyond the level factor": "剔除总体水平后",
    "Axis": "维度",
    "mean r": "平均 r",
    "most distinct from": "最不相关",
    "most redundant with": "最冗余",

    /* ---- scatter */
    "x axis:": "X 轴：",
    "output price ($/M)": "输出价格（$/百万 tokens）",
    "input price ($/M)": "输入价格（$/百万 tokens）",
    "output speed (tok/s)": "输出速度（tok/s）",
    "context window": "上下文窗口",
    "click a dot to add it to the radar · highlighted = selected": "点击圆点加入雷达图 · 高亮 = 已选",
    "output price, $ per 1M tokens (log)": "输出价格，$/百万 tokens（对数轴）",
    "input price, $ per 1M tokens (log)": "输入价格，$/百万 tokens（对数轴）",
    "output speed, tokens/s": "输出速度，tokens/s",

    /* ---- drawer */
    "measured": "实测",
    "partial evidence": "部分证据",
    "estimated": "推断",
    "not supported": "不支持",
    "capability score (0–100)": "能力分（0–100）",
    "80% credible interval": "80% 置信区间",
    "evidence mass (families)": "证据量（评测家族数）",
    "vs own level": "相对自身水平",
    "Why there is no direct measurement": "为什么没有直接测量",
    "Benchmarks for this axis": "该维度的基准结果",
    "Benchmarks that define this axis (population)": "定义该维度的基准（总体）",
    "no benchmarks in this axis for this model": "该模型在该维度没有基准结果",
    "What this axis measures": "该维度的含义",
    "Evaluation instruments grouped into this axis": "归入该维度的评测工具",
    "Other models selected on this axis": "该维度上的其他已选模型",
    "click a row to open its evidence": "点击一行查看其证据",
    "Benchmark": "基准",
    "raw": "原始分",
    "rank": "排名",
    "median": "中位数",
    "source": "来源",
    "lower better": "越低越好",
    "Family": "评测家族",
    "benchmarks": "包含基准",
    "Model context": "模型信息",
    "overall level": "总体水平",
    "benchmarks reported": "已报告基准",
    "params": "参数量",
    "context": "上下文",
    "price": "价格",
    "speed": "速度",
    "modality": "模态",
    "license": "许可证",
    "family": "系列",
    "released": "发布时间",
    "price tier": "价格档位",
    "free": "免费",
    "self-hosted": "自托管",
    "cheap": "低价",
    "mid": "中价",
    "premium": "高价",
    "frontier": "旗舰价",
    "proprietary": "闭源",

    /* ---- header */
    "☰ Models": "☰ 模型",
    "◐ Theme": "◐ 主题",
    "LLM Capability Atlas": "LLM 能力图谱",

    "Instruction & Reliability": "指令遵循与可靠性",
    "Vision & Documents": "视觉与文档",
    "Knowledge": "知识",
    "Mathematics": "数学",
    "Algorithmic Coding": "算法编程",
    "Software Engineering": "软件工程",
    "Agentic Tool Use": "智能体工具使用",
    "Information Discovery": "信息发现",
    "Long Context": "长上下文",
    "Multilingual": "多语言",
    "Vision": "视觉",
    "Video": "视频",
    "partial": "部分实测",
    "Video Understanding": "视频理解",
    "Creative & Design": "创意与设计",
    "Professional Work": "专业工作",
    "Abstract & Scientific Reasoning": "抽象与科学推理",
    "Qwen4-35B-A3B in context": "Qwen4-35B-A3B 的定位",
    "35B total / 3B active MoE · 1M context · text+image+video · $0.06 / $0.48 per M · Apache-2.0":
      "35B 总参数 / 3B 激活 MoE · 100 万上下文 · 文本+图像+视频 · $0.06 / $0.48 每百万 tokens · Apache-2.0",
    "Know": "知识",
    "Reason": "推理",
    "Math": "数学",
    "Code": "代码",
    "SWE": "软工",
    "Agent": "智能体",
    "Research": "研究",
    "Work": "工作",
    "Instruct": "指令",
    "LongCtx": "长文本",
    "Multi": "多语",
    "Creative": "创意",

    /* ---- dimension blurbs (verbatim from the export payload) */
    "Breadth and depth of factual, academic and domain knowledge.": "事实性、学术与领域知识的广度与深度。",
    "Novel-problem reasoning: fluid intelligence, research-level physics/science.":
      "面向新问题的推理：流体智力、科研级物理/科学问题。",
    "Competition and research mathematics, incl. visually presented problems.":
      "竞赛与研究数学，包括以图形方式呈现的题目。",
    "Writing correct code for well-specified problems; competitive programming.":
      "为规格明确的问题写出正确代码；竞赛编程。",
    "Repository-scale engineering: debugging, patching, long-horizon code work.":
      "仓库级工程：调试、打补丁、长周期代码工作。",
    "Operating terminals, tools, MCP servers and APIs to finish multi-step tasks.":
      "操作终端、工具、MCP 服务与 API 完成多步任务。",
    "Search, browsing, evidence gathering and synthesis under uncertainty.":
      "在不确定条件中搜索、浏览、收集证据并综合。",
    "Economically valuable deliverables in finance, law, health, ops, analysis.":
      "金融、法律、医疗、运营、分析中具有经济价值的交付物。",
    "Precise constraint following, honesty about uncertainty, resisting gaming.":
      "精确遵循约束、对不确定性保持诚实、不被刷分策略诱导。",
    "Retrieval, reasoning and coherence over 100K+ token inputs.":
      "在 10 万 token 以上输入中的检索、推理与连贯性。",
    "Images, charts, screenshots, scanned documents; OCR and grounding.":
      "图像、图表、截图、扫描件；OCR 与定位。",
    "Temporal and multimodal reasoning over video.": "视频上的时序与多模态推理。",
    "Competence outside English, incl. low-resource languages.":
      "英语之外的能力，包括低资源语言。",
    "Open-ended generation quality: design, writing, humour, visual artifacts.":
      "开放式生成质量：设计、写作、幽默、视觉产物。",
  };

  var TIER_ZH = { inferred: "推断", estimated: "推断", partial: "部分实测", measured: "实测", "not supported": "不支持" };

  var RX = [
    [/^(inferred|estimated|partial|measured|not supported)( \(no direct benchmark\))?( — modality has no (video|image) input)? \[([^\]]*)\]$/,
      function (m, tier, nodb, mod, kind, rng) {
        return TIER_ZH[tier] + (nodb ? "（无直接基准）" : "") + (mod ? " · 该模态没有" + (kind === "video" ? "视频" : "图像") + "输入" : "") + " [" + rng + "]";
      }],
    [/^everything correlates with everything: one general capability factor dominates \(mean r (-?[\d.]+)\)$/,
      "一切都与一切相关：单一通用能力因子占据主导（平均 r $1）"],
    [/^deviations from each model's own level \(mean r (-?[\d.]+)\) — which axes still move together once overall strength is removed$/,
      "相对各模型自身水平的偏差（平均 r $1）—— 剔除总体强度后，哪些维度仍然同向变动"],
    [/^Computed on the (\d+) models with ≥(\d+) measured axes\. The shared general factor dominates the raw matrix \(mean r (-?[\d.]+)\), so the level-adjusted matrix is the informative one for profile claims\. Residual correlations are small and should be read as hints, not established structure\.$/,
      "基于已测维度 ≥$2 个的 $1 个模型计算。原始矩阵由共享的通用因子主导（平均 r $3），因此做轮廓判断应看剔除水平后的矩阵。残差相关很小，只应视为线索，而非已确立的结构。"],
    [/^(\d+) shown · click to add or remove · max 8$/, "$1 个 · 点击添加或移除 · 最多 8 个"],
    [/^(\d+) evidence-derived capability axes · (\d+) models( · December 2026)?$/, "$1 个由证据推导的能力维度 · $2 个模型 · 2026 年 12 月"],
    [/^(\d+) models · (\d+) benchmarks · ([\d,]+) scores · data (.+)$/, "$1 个模型 · $2 个基准 · $3 条分数 · 数据 $4"],
    [/^(\d+) models measured$/, "已测 $1 个模型"],
    [/^n(\d+)$/, "$1 个"],
    [/^rank #(\d+) of (\d+)$/, "第 $1 / $2 名"],
    [/^#(\d+) of (\d+) · (\d+) benches · (\d+)\/14 axes$/, "第 $1/$2 · $3 个基准 · $4/14 维"],
    [/^([\d.]+) · #(\d+) of (\d+) · (\d+) benches · (\d+)\/14 axes$/, "$1 · 第 $2/$3 · $4 个基准 · $5/14 维"],
    [/^level · rank #(\d+) of (\d+) general$/, "水平 · 通用模型第 $1 / $2 名"],
    [/^(\d+)\/(\d+) dimensions measured$/, "已测 $1/$2 个维度"],
    [/^dimensions measured$/, "已测维度数"],
    [/^\$ per 100 level pts$/, "每 100 能力分的价格"],
    [/^Nearest models by overall level: (.*)$/, "总体水平最接近的模型：$1"],
    [/^([\d.]+) pts$/, "$1 分"],
    [/^relative strengths \((.*)\)$/, "相对优势（$1）"],
    [/^weakest measured \((.*)\)$/, "最弱维度（$1）"],
    [/^(\d+) raw results · (\d+)\/14 axes measured$/, "$1 条原始结果 · 已测 $2/14 维"],
    [/^(\d+) in \/ (.+) out per M tokens$/, "输入 $1 / 输出 $2 每百万 tokens"],
    [/^(\d+) tok\/s · ([\d.]+)s TTFT$/, "$1 tok/s · 首字延迟 $2s"],
    [/^(\d+) in \/ (.+) out$/, "输入 $1 / 输出 $2"],
    [/^All (\d+) models$/, "全部 $1 个模型"],
    [/^(\d+)\/(\d+) families measured$/, "已测 $1/$2 个家族"],
    [/^All (\d+) models$/, "全部 $1 个模型"],
    [/^Sorted by (\w+) (descending|ascending) · click a row to add\/remove it from the radar · bar profile: measured = bright, inferred = faint$/,
      function (m, k, dirw) {
        return "按" + (SORTWORD[k] || k) + (dirw === "descending" ? "降序" : "升序") +
          "排序 · 点击行可加入/移出雷达图 · 条形轮廓：亮 = 实测，暗 = 推断";
      }],
    [/^all providers \((\d+)\)$/, "全部厂商（$1）"],
    [/^(\d+) families$/, "$1 个家族"],
    [/^Evaluation instruments grouped into this axis \((\d+) families\)$/, "归入该维度的评测工具（$1 个家族）"],
    [/^Benchmarks for this axis · (.+)$/, "该维度的基准结果 · $1"],
    [/^ring scale ([\d.]+)–([\d.]+) \(shared min–max zoom\)$/, "环刻度 $1–$2（统一最大-最小缩放）"],
    [/^capability profile \((.+)\)$/, "能力轮廓（$1）"],
    [/^Best capability per unit of (.+)$/, function (m, u) { return "每单位" + (SORTWORD[u] || D[u] || u) + "的最强能力"; }],
    [/^●\s*measured\s+◐\s*partial \(single family\)\s+○\s*inferred from other axes\s*·\s*bracketed = 80% credible interval\s*·\s*signed value = deviation from the model's own level \(its profile\)$/,
      "● 实测　◐ 部分实测（单一评测家族）　○ 由其他维度推断　·　方括号 = 80% 置信区间　·　正负号 = 相对自身水平的偏差（轮廓）"],
    [/^capability score \(0–100\)$/, "能力分数（0–100）"],
    [/^80% credible interval$/, "80% 置信区间"],
    [/^evidence mass \(families\)$/, "证据量（评测家族数）"],
    [/^vs own level$/, "相对自身水平"],
    [/^Why there is no direct measurement$/, "为什么这里没有直接测量"],
    [/^Benchmarks for this axis(?: · (.+))?$/, function (m, who) { return "该维度的基准结果" + (who ? " · " + who : ""); }],
    [/^No benchmark in this dimension was reported for (.+) in the source data\.$/, "源数据中没有 $1 在这个维度上的基准结果。"],
    [/^The value is predicted from the model's measured dimensions using the empirical correlation structure$/, "该值由模型已测维度、按经验相关结构推断"],
    [/^\(ridge regression on the 14-dimensional profile, then pooled with the model's overall level\)\.$/, "（对 14 维轮廓做岭回归，再与该模型的总体水平合并）。"],
    [/^Evaluation families used on this axis$/, "该维度用到的评测家族"],
    [/^(\d+) raw results$/, "$1 条原始结果"],
    [/^colou?r = provider$/, "颜色 = 厂商"],
    [/^open-weight$/, "开放权重"],
    [/^Plotted$/, "已选"],
    [/^ring scale ([\d.]+)–([\d.]+) · one shared min–max zoom$/, "环刻度 $1–$2 · 统一 min–max 缩放"],
    [/^deviation from each model's own level · ±8 pts reaches the rim$/, "相对各自水平的偏差 · ±8 分到达外圈"],
    [/^absolute 0–100 · 50 = median model$/, "绝对分 0–100 · 50 = 中位模型"],
    [/^colour = provider hue · hover a name for a preview$/, "颜色 = 厂商色相 · 悬停名称可预览"],
    [/^tick models in the sidebar to plot them$/, "在左侧列表中勾选模型即可绘制"],
    [/^(\d+) models · (\d+) benchmarks · ([\d,]+) scores · BenchLM\.ai \(CC BY-NC 4\.0\)$/,
     "$1 个模型 · $2 个基准 · $3 条分数 · BenchLM.ai（CC BY-NC 4.0）"],
    [/^(\d+) plotted$/, "$1 条曲线"],
    [/^search (\d+) models…\s+\( \/ \)$/, "搜索 $1 个模型…（ / ）"],
    [/^line colour = provider hue \(Anthropic clay, OpenAI green, DeepSeek blue, Alibaba violet …\), shifted a step when two plotted models would otherwise collide\. Same model, same colour, in every view\.$/,
      "线条颜色 = 厂商色相（Anthropic 陶土色、OpenAI 绿、DeepSeek 蓝、阿里紫……），若两条线会撞色则偏移一档。同一模型在任何视图中颜色一致。"],
    [/^Computed on the (\d+) models with ≥8 measured axes\.\s*The shared general factor dominates\s*the raw matrix \(mean r (-?[\d.]+)\), so the level-adjusted matrix is the informative one for profile claims\.\s*Residual correlations are small and should be read as hints, not established structure\.$/,
      function (m, n, r) {
        return "基于 " + n + " 个已测维度 ≥8 的模型计算。共同的一般因子主导了原始矩阵（平均 r " + r +
          "），因此判断轮廓时应看剔除水平后的矩阵。剔除后的相关系数不大，应当作线索而非既定结构。";
      }],
    [/^proprietary$/, "闭源专有"],
  ];

  var SORTWORD = { level: "总体水平", name: "名称", creator: "厂商", rank: "排名", release: "发布时间",
                   breadth: "维度数", nBench: "基准数", pout: "输出价格", ctx: "上下文", tps: "速度" };

  function one(s) {
    if (Object.prototype.hasOwnProperty.call(D, s)) return D[s];
    for (var i = 0; i < RX.length; i++) {
      if (!RX[i][0].test(s)) continue;
      var rep = RX[i][1];
      return s.replace(RX[i][0], rep);
    }
    return null;
  }

  function tr(s) {
    if (s == null) return s;
    var whole = one(s);
    if (whole != null) return whole;
    if (s.indexOf(" · ") >= 0) {
      var parts = s.split(" · "), changed = false;
      for (var i = 0; i < parts.length; i++) {
        var p = parts[i], q = one(p);
        if (q != null && q !== p) { parts[i] = q; changed = true; }
      }
      if (changed) return parts.join(" · ");
    }
    return s;
  }

  var lang = "en";
  var ATTRS = ["placeholder", "title", "aria-label"];

  function walkNode(node) {
    var i, kids = node.childNodes;
    if (node.nodeType === 3) {
      var raw = node.nodeValue, t = raw.trim();
      if (!t) return;
      if (lang === "zh") {
        if (node.__en == null) node.__en = raw;
        var zh = tr(t);
        if (zh !== t) node.nodeValue = raw.replace(t, zh);
      } else if (node.__en != null) {
        node.nodeValue = node.__en; node.__en = null;
      }
      return;
    }
    if (node.nodeType !== 1) return;
    for (i = 0; i < ATTRS.length; i++) {
      var a = ATTRS[i], v = node.getAttribute && node.getAttribute(a);
      if (!v) continue;
      if (lang === "zh") {
        if (!node.__enAttr) node.__enAttr = {};
        if (node.__enAttr[a] == null) node.__enAttr[a] = v;
        node.setAttribute(a, tr(v));
      } else if (node.__enAttr && node.__enAttr[a] != null) {
        node.setAttribute(a, node.__enAttr[a]);
      }
    }
    for (i = 0; i < kids.length; i++) walkNode(kids[i]);
  }

  function applyStatic() {
    var els = document.querySelectorAll("[data-zh]");
    for (var i = 0; i < els.length; i++) {
      var e = els[i];
      if (lang === "zh") {
        var zh = e.getAttribute("data-zh");
        if (/<[a-z]/i.test(zh)) e.innerHTML = zh; else e.textContent = zh;
      } else {
        var en = e.getAttribute("data-en");
        if (/<[a-z]/i.test(en)) e.innerHTML = en; else e.textContent = en;
      }
    }
    var ph = document.querySelectorAll("[data-zh-ph]");
    for (var j = 0; j < ph.length; j++) {
      ph[j].setAttribute("placeholder", lang === "zh" ? ph[j].getAttribute("data-zh-ph") : ph[j].getAttribute("data-en-ph"));
    }
  }

  function applyAll() {
    document.documentElement.setAttribute("data-lang", lang);
    document.documentElement.setAttribute("lang", lang === "zh" ? "zh-CN" : "en");
    document.title = lang === "zh" ? "LLM 能力图谱 — 2026 年 12 月" : "LLM Capability Atlas — December 2026";
    applyStatic();
    walkNode(document.body);
    var btn = document.getElementById("btnLang");
    if (btn) btn.textContent = lang === "zh" ? "中 / EN" : "EN / 中";
  }

  function setLang(l, quiet) {
    lang = l === "zh" ? "zh" : "en";
    try { localStorage.setItem("atlas-lang", lang); } catch (e) {}
    try { history.replaceState(null, "", location.pathname + location.search + location.hash.replace(/[?&]lang=\w+/, "")); } catch (e) {}
    if (!quiet) applyAll();
  }

  function init() {
    // ?lang= may arrive in the query string (shared link) or in the hash (in-app routes)
    var q = new URLSearchParams(
      (location.search || "").replace(/^\?/, "") + "&" + ((location.hash || "").split("?")[1] || ""));
    var saved = q.get("lang");
    if (!saved) { try { saved = localStorage.getItem("atlas-lang"); } catch (e) {} }
    if (!saved) saved = (navigator.language || "en").toLowerCase().indexOf("zh") === 0 ? "zh" : "en";
    lang = saved === "zh" ? "zh" : "en";
    applyAll();
    var btn = document.getElementById("btnLang");
    if (btn) btn.onclick = function () { setLang(lang === "zh" ? "en" : "zh"); };
    document.addEventListener("keydown", function (e) {
      if (e.target && /input|select|textarea/i.test(e.target.tagName)) return;
      if (e.key === "l") setLang(lang === "zh" ? "en" : "zh");
    });
    window.addEventListener("hashchange", function () {
      var qq = new URLSearchParams((location.hash || "").split("?")[1] || "");
      var w = qq.get("lang");
      if (w && (w === "zh") !== (lang === "zh")) { lang = w === "zh" ? "zh" : "en"; applyAll(); }
    });
    if (lang !== "zh") return;
    // every render is re-translated in place; new nodes are caught here
    var pending = null;
    new MutationObserver(function (muts) {
      if (lang !== "zh") return;
      if (pending) return;
      pending = requestAnimationFrame(function () {
        pending = null;
        for (var i = 0; i < muts.length; i++) {
          var t = muts[i].target;
          if (muts[i].type === "childList") {
            for (var k = 0; k < muts[i].addedNodes.length; k++) walkNode(muts[i].addedNodes[k]);
          } else if (t && t.nodeType === 3) { walkNode(t.parentNode || t); } else if (t) walkNode(t);
        }
      });
    }).observe(document.body, { childList: true, subtree: true, characterData: true });
  }

  window.ATLAS_I18N = { tr: tr, setLang: setLang, get lang() { return lang; }, apply: applyAll };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
