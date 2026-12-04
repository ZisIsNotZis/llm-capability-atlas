"""Capability dimension definitions and the benchmark -> (dimension, family) map.

Design notes
------------
* `family` groups repeat measurements of the *same* underlying evaluation
  (AA mirror vs Vals mirror vs provider report of GPQA; Terminal-Bench 2.0/2.1/4.0).
  A dimension score averages family scores, so a benchmark measured by five
  mirrors does not get five times the weight.
* Aggregate indices (AA Intelligence Index, AA Coding Index, ...) are NOT scored.
  They are kept as external validation targets.
* `sign` = -1 for lower-is-better benchmarks (flipped after percentile scoring).
"""

DIMENSIONS = [
    dict(key="knowledge", label="Knowledge", short="Know",
         blurb="Breadth and depth of factual, academic and domain knowledge."),
    dict(key="reasoning", label="Abstract & Scientific Reasoning", short="Reason",
         blurb="Novel-problem reasoning: fluid intelligence, research-level physics/science."),
    dict(key="math", label="Mathematics", short="Math",
         blurb="Competition and research mathematics, incl. visually presented problems."),
    dict(key="code", label="Algorithmic Coding", short="Code",
         blurb="Writing correct code for well-specified problems; competitive programming."),
    dict(key="swe", label="Software Engineering", short="SWE",
         blurb="Repository-scale engineering: debugging, patching, long-horizon code work."),
    dict(key="agent", label="Agentic Tool Use", short="Agent",
         blurb="Operating terminals, tools, MCP servers and APIs to finish multi-step tasks."),
    dict(key="research", label="Information Discovery", short="Research",
         blurb="Search, browsing, evidence gathering and synthesis under uncertainty."),
    dict(key="work", label="Professional Work", short="Work",
         blurb="Economically valuable deliverables in finance, law, health, ops, analysis."),
    dict(key="instruct", label="Instruction & Reliability", short="Instruct",
         blurb="Precise constraint following, honesty about uncertainty, resisting gaming."),
    dict(key="longctx", label="Long Context", short="LongCtx",
         blurb="Retrieval, reasoning and coherence over 100K+ token inputs."),
    dict(key="vision", label="Vision & Documents", short="Vision",
         blurb="Images, charts, screenshots, scanned documents; OCR and grounding."),
    dict(key="video", label="Video Understanding", short="Video",
         blurb="Temporal and multimodal reasoning over video."),
    dict(key="multilingual", label="Multilingual", short="Multi",
         blurb="Competence outside English, incl. low-resource languages."),
    dict(key="creative", label="Creative & Design", short="Creative",
         blurb="Open-ended generation quality: design, writing, humour, visual artifacts."),
]

# signature -> (dimension, family, sign)
M = {}


def add(dim, family, keys, sign=1):
    for k in keys:
        M[k] = (dim, family, sign)


# ---------------------------------------------------------------- knowledge
add("knowledge", "hle", ["aaHle", "hle", "hleNoTools", "hleWithTools", "hleVerified"])
add("knowledge", "gpqa", ["aaGpqaDiamond", "gpqa", "gpqaDiamond", "valsGpqaDiamond"])
add("knowledge", "omniscience", ["omniscienceAccuracy"])
add("knowledge", "mmlupro", ["mmluPro", "valsMmluPro", "aaMmluPro", "mmluProX"])
add("knowledge", "mmlu", ["mmlu", "mmluRedux"])
add("knowledge", "supergpqa", ["superGpqa"])
add("knowledge", "simpleqa", ["simpleQa"])
add("knowledge", "ceval", ["cEval"])
add("knowledge", "hfe", ["humanitysFirstExam"])
add("knowledge", "assetsops", ["failureSensorIq", "labBench2", "bioBasicsBench", "medXpertQaText",
                               "singleCellBench", "frontierScienceResearch", "physicianBench",
                               "bioMysteryBenchHumanHard", "mmluProArcee"])
add("knowledge", "healthbench", ["aaHealthBench", "healthBench", "aaHealthBenchProfessional"])

# ---------------------------------------------------------------- reasoning
add("reasoning", "arc", ["arcAgi1", "arcAgi2", "arcAgi3", "arcAgi3ProviderAdapter"])
add("reasoning", "critpt", ["critpt"])
add("reasoning", "frontierphysics", ["frontierPhysics"])
add("reasoning", "stembench", ["stemBench120"])
add("reasoning", "connections", ["nytConnections"])
add("reasoning", "chess", ["chessPuzzles"])
add("reasoning", "mystery", ["mysteryGamePuzzles"])
add("reasoning", "stealthmark", ["stealthMark"])
add("reasoning", "furniture", ["furnitureAssembly"])
add("reasoning", "ebr", ["ebrBench"])
add("reasoning", "baba", ["babaIsBench"])
add("reasoning", "clocktower", ["clocktowerBench"])
add("reasoning", "go", ["gameArenaGo"])
add("reasoning", "bbh", ["bbh", "drop", "graphwalksBfs256k1m", "deepPlanning"])

# ---------------------------------------------------------------- math
add("math", "frontiermath", ["frontierMathV2Tiers13", "frontierMathV2Tier4", "apex"])
add("math", "aime", ["aime2024", "aime2025", "aime2026", "aaAime2025"])
add("math", "hmmt", ["hmmtFeb2025", "hmmtNov2025", "hmmtFeb2026"])
add("math", "math500", ["math500", "aaMath500", "gsm8k", "aime2025Arcee"])
add("math", "dynamath", ["apexShortlist"])
add("math", "imo", ["imoAnswerBench"])
add("math", "mmmath", ["mmAnswerBench"])

# ---------------------------------------------------------------- code
add("code", "livecodebench", ["liveCodeBenchV6", "liveCodeBenchV5", "aaLiveCodeBench",
                              "liveCodeBenchPro", "liveCodeBenchEfficient", "valsLiveCodeBench"])
add("code", "humaneval", ["humaneval", "liveCodeBench"])
add("code", "scicode", ["sciCode", "aaSciCode"])
add("code", "vulcan", ["vulcanBench", "vulcanBenchV4"])
add("code", "codeforces", ["codeforcesElo", "codeforces"])

# ---------------------------------------------------------------- SWE
add("swe", "swebench", ["sweVerified", "valsSweBench", "sweVerifiedArcee", "sweRebench"])
add("swe", "swepro", ["swePro"])
add("swe", "deepswe", ["deepSwe", "maxxBench"])
add("swe", "nl2repo", ["nl2Repo", "sweAtlasCodebaseQna"])
add("swe", "frontierswe", ["frontierSweV2"])
add("swe", "frontiercode", ["frontierCode", "frontierCode2", "frontierCode11Extended"])
add("swe", "bughunt", ["bug-hunt-bench"])
add("swe", "programbench", ["programBench"])
add("swe", "mirrorcode", ["mirrorCode", "compileBench", "otelBench"])
add("swe", "swemultilingual", ["sweMultilingual"])
add("swe", "swemultimodal", ["sweMultimodal"])
add("swe", "vibecode", ["vibeCodeBench"])
add("swe", "reactnative", ["reactNativeEvals", "openHarmonyBench", "scarfBench"])
add("swe", "posttrain", ["postTrainBench1", "postTrainBench11", "postTrainBench12", "frontierMl"])
add("swe", "swemarathon", ["sweMarathon"])
add("swe", "cursorbench", ["cursorBench31", "cursorBench32", "cursorBench40", "cursorBench41"])
add("swe", "agenticrl", ["agenticRlBench"])
add("swe", "webdev", ["qwenWebBench", "vision2Web"])

# ---------------------------------------------------------------- agentic
add("agent", "tb2", ["terminalBench2", "terminalBench21", "aaTerminalBench21",
                     "valsTerminalBench21", "terminalBenchHard", "frontierBench"])
add("agent", "tb4", ["terminalBench4", "terminalBench41", "aaTerminalBench4"])
add("agent", "others_agent", ["terminalBenchScience", "shellBench"])
add("agent", "tau", ["tau2Bench", "tau3Bench", "aaTau3Banking", "vitaBench"])
add("agent", "bfcl", ["bfclV3", "bfclV4"])
add("agent", "mcpatlas", ["mcpAtlas"])
add("agent", "toolathlon", ["toolathlon", "toolathlonVerified"])
add("agent", "osworld", ["osWorldVerified", "osWorld2", "osWorld21", "osWorld21Offline",
                         "webArenaVerified", "androidWorld", "mcpTasks", "roboDojoSim"])
add("agent", "automation", ["automationBench", "aaAutomationBench"])
add("agent", "claw", ["clawEval", "qwenClawBench", "pinchBench", "hermesBench", "hermesIndex",
                      "benchflowSkillsBench", "skillsBench"])
add("agent", "gert", ["gertLabs", "spireClimb", "mazeBench"])
add("agent", "agentslastexam", ["agentsLastExam"])
add("agent", "apexagents", ["apexAgents"])

# ---------------------------------------------------------------- research
add("research", "browsecomp", ["browseComp"])
add("research", "deepsearch", ["deepSearchQa", "wideResearch", "researchClawBench"])
add("research", "gdpval", [])  # GDPval is professional work, see below
add("research", "dragons", ["draco"])

# ---------------------------------------------------------------- professional
add("work", "briefcase", ["aaBriefcaseElo", "aaGdpPdf", "gdpvalBillableRate"])
add("work", "gdpval", ["gdpvalAa", "gdpvalAaNormalized"])
add("work", "cowork", ["coworkBench"])
add("work", "apexprof", ["apexAgentsAa", "financeAgentV2", "qualsBench"])
add("work", "jobbench", ["jobBench", "dayjob", "dayjobHealthcare", "apprenticeBench", "lifeVal"])
add("work", "briefcase", ["aaBriefcaseElo", "aaGdpPdf", "gdpvalBillableRate", "aaBriefcaseRubric"])
add("work", "legal", ["aaHarveyLab", "aaHarveyLabV11", "legalAgentBenchAllPass",
                      "legalAgentBenchCriterionPass", "legalAgentBenchHeldoutAllPass",
                      "legalAgentBenchHeldoutCriterionPass"])
add("work", "health", ["healthBench", "healthBenchHard", "healthBenchProfessional",
                       "healthBenchProfessionalRaw", "healthBenchLengthAdjusted"])
add("work", "itops", ["aaItbench", "aaEnterpriseOpsGym"])
add("work", "analyst", ["aaAnalystAgent"])
add("work", "mka", ["mka"])
add("work", "cyber", ["cyberGym", "aaCyberGymE2e", "aaCweBench", "cweBenchV1", "cweBenchV2",
                      "aaDeepsecBench", "exploitGym", "exploitBench", "exploitBenchInternalPort",
                      "secBenchPro", "binaryAudit"])

# ---------------------------------------------------------------- instruction
add("instruct", "ifbench", ["ifBench", "aaIfBench"])
add("instruct", "ifeval", ["ifeval"])
add("instruct", "hallucination", ["omniscienceHallucinationRate"], sign=-1)
# safety/robustness measured on too few models for an axis; reported as extra evidence
SAFETY = {"honeyBench": -1, "graySwanIpi15": -1, "exploitGymHoneypot": -1}

# ---------------------------------------------------------------- long context
add("longctx", "lcr", ["lcr", "aaLcr"])
add("longctx", "mlcr", ["aaMlcr"])
add("longctx", "longbench", ["longBenchV2"])
add("longctx", "mrcr", ["mrcrv2"])

# ---------------------------------------------------------------- vision
add("vision", "mmmupro", ["mmmuPro", "aaMmmuPro", "mmmuProPython"])
add("vision", "mmmu", ["mmmu"])
add("vision", "charxiv", ["charxiv", "charxivNoTools", "chartography", "chartographyWithTools"])
add("vision", "mathvision", ["mathVision"])
add("vision", "parsebench", ["parseBenchLlamaIndex", "parseBench2LlamaIndex",
                             "extractBenchLlamaIndex", "extractBenchPro", "omniDocBench15", "ccOcr"])
add("vision", "screenspot", ["screenSpotPro"])
add("vision", "ocr", ["ocrBenchV2", "mmLongBenchDoc", "perceptionBench", "ai2dTest",
                      "weMath", "dynaMath", "groundingMe", "officeQa", "benchCadVision2Code",
                      "benchCadVision2CodeWithTools", "zeroBenchPython"])
add("vision", "erqa", ["erqa", "simpleVqa", "realWorldQa", "vStar", "babyVision",
                       "babyVisionPython", "zeroBench", "countBench", "refcocoAvg",
                       "factsMultimodal", "officeQaPro", "medXpertQaMm"])

# ---------------------------------------------------------------- video
add("video", "videommmu", ["videoMmmu"])
add("video", "videomme", ["videoMmeWithSub", "videoMmeNoSub"])
add("video", "mlvu", ["mlvuAvg", "mmvu"])
add("video", "videoindex", ["videoIndex"])
add("video", "videoqa", ["deepmindVideoQa", "lvBench"])

# ---------------------------------------------------------------- multilingual
add("multilingual", "include", ["include"])
add("multilingual", "mmmlu", ["mmmlu", "aaGlobalMmluLite", "valsMmlu"])
add("multilingual", "gmmlu", ["gmmlu", "milu"])
add("multilingual", "mgsm", ["mgsm"])
add("multilingual", "polymath", ["polyMath", "nova63", "maxife"])
add("multilingual", "kmmlupro", ["kmmluPro", "mmmluPro"])

# ---------------------------------------------------------------- creative
add("creative", "designarena", ["designArenaWebsite", "landingPageArena", "landmarkArena",
                                "chartArena", "pelicanArena", "asciiArena", "code2Video",
                                "code2VideoArena", "deckArena", "corpSpeakArena", "aaBriefcaseElo2"])
add("creative", "joke", ["jokeArena"])

# ---------------------------------------------------------------- excluded
EXCLUDE_AGGREGATES = {
    "artificialAnalysis", "aaCodingIndex", "aaAgenticIndex", "aaOmniscienceIndex",
    "aaCyberIndex", "hermesIndex", "aaOpennessIndex", "aaScicodeIndex",
    "aiderPolyglot", "valsIndex", "aaIntelligenceIndex", "aaMathIndex",
}
EXCLUDE_NONCAPABILITY = {"kimiHalluBench", "kimiHalluBenchHardTools", "voxPopuliWer",
                         "mmEmbedVideoRetrieval", "mmEmbedVideoClassification"}
EXCLUDE_NONCAPABILITY |= set(SAFETY)
EXCLUDE_NONCAPABILITY |= {k for k in () }
EMBED_EXCLUDE_PREFIX = ("perplexityDecision",)

WEIGHTS = {}  # optional per-family weight overrides: (dim, family) -> float
