let PROBLEM_IDS = [
  "paper_lava_trap",
  "lcb_2847",
  "lcb_2777",
  "lcb_2727",
  "lcb_2800",
  "paper_special_keyboard",
  "lcb_2792",
  "lcb_2845",
  "lcb_2784",
  "lcb_2849",
];
let PROBLEM_META = {};
let currentProblemIndex = 0;
let problemId = PROBLEM_IDS[currentProblemIndex];
let activeModel = null;
const STUDY_PARAMS = new URLSearchParams(window.location.search);
const STUDY_MODE = STUDY_PARAMS.get("study_mode") || "human";
const IS_LLM_EXPERIMENT = STUDY_MODE === "llm";
const LLM_RUN_ID = IS_LLM_EXPERIMENT
  ? STUDY_PARAMS.get("run_id")
  : null;
const LLM_BLOCK_ORDER = IS_LLM_EXPERIMENT
  ? STUDY_PARAMS.get("block_order")
  : null;

// Replace these with your actual survey URLs before running the study.
const SURVEY_URLS = {
  pre_first: "https://example.com/pre-condition-1",
  post_first: "https://example.com/post-condition-1",
  pre_second: "https://example.com/pre-condition-2",
  post_second: "https://example.com/post-condition-2",
  final: "https://example.com/final-comparison",
};

let studyAssignment = null;
let solvedProblems = new Set();
let completedSurveys = {
  pre_first: false,
  post_first: false,
  pre_second: false,
  post_second: false,
  final: false,
  first_half: false,
  second_half: false,
};
let pendingSurveyPhase = null;

let starterCode = "";
let editor = null;
let lastSelectedOption = null;
let lastRawHelperResponse = "";
let lastSelectionUncertainty = null;
let lastLearningSupport = null;
let llmRunCondition = null;
const experimentSessionId =
  window.crypto && window.crypto.randomUUID
    ? window.crypto.randomUUID()
    : `session_${Date.now()}_${Math.random().toString(16).slice(2)}`;
let taskStartedAt = performance.now();
let pendingEditSource = "participant";
let editLogTimer = null;

const OPTION_ORDER = [
  "concept_suggestion",
  "code_suggestion",
  "direct_code",
];

let localOptionCounts = {
  concept_suggestion: 0,
  code_suggestion: 0,
  direct_code: 0,
};

function applyParticipantBlinding() {
  if (!IS_LLM_EXPERIMENT) {
    return;
  }

  [
    "selectedOptionBox",
    "metricsBox",
    "summaryBox",
    "studySummaryHeader",
    "refreshSummaryBtn",
  ].forEach((id) => {
    const element = document.getElementById(id);
    if (element) {
      element.hidden = true;
      element.setAttribute("aria-hidden", "true");
    }
  });
}

function getTaskPosition() {
  return currentProblemIndex + 1;
}

function getTaskElapsedMs() {
  return Math.max(
    0,
    Math.round(performance.now() - taskStartedAt)
  );
}

function experimentEventPayload(
  eventType,
  details = {}
) {
  return {
    event_type: eventType,
    participant_id: getParticipantId(),
    session_id: experimentSessionId,
    problem_id: getCurrentProblemId(),
    method: getMethod(),
    phase: getPhaseForIndex(currentProblemIndex),
    task_position: getTaskPosition(),
    client_timestamp_ms: Date.now(),
    task_elapsed_ms: getTaskElapsedMs(),
    selected_option: lastSelectedOption,
    ...details,
  };
}

async function logExperimentEvent(
  eventType,
  details = {}
) {
  try {
    await fetch("/events", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(
        experimentEventPayload(eventType, details)
      ),
      keepalive: true,
    });
  } catch (error) {
    console.warn("Could not record experiment event", error);
  }
}

function stableHash(text) {
  let hash = 0;
  const value = String(text || "pilot");

  for (let i = 0; i < value.length; i += 1) {
    hash = (hash * 31 + value.charCodeAt(i)) >>> 0;
  }

  return hash;
}

function getSplitIndex() {
  return Math.floor(PROBLEM_IDS.length / 2);
}

/*
 * Only the active set is exposed to the interface.
 *
 * Before the first survey:
 *   Problems 1-5 are visible.
 *
 * After the first survey:
 *   Problems 6-10 are visible as Set 2 problems 1-5.
 */
function getVisibleProblemRange() {
  const splitIndex = getSplitIndex();

  if (
    completedSurveys.first_half &&
    currentProblemIndex >= splitIndex
  ) {
    return {
      start: splitIndex,
      end: PROBLEM_IDS.length,
    };
  }

  return {
    start: 0,
    end: splitIndex,
  };
}

/*
 * Keeps the participant inside the correct set when saved progress
 * is loaded or the participant ID is changed.
 */
function alignCurrentProblemToProgress() {
  const splitIndex = getSplitIndex();

  if (completedSurveys.first_half) {
    if (
      currentProblemIndex < splitIndex ||
      currentProblemIndex >= PROBLEM_IDS.length
    ) {
      currentProblemIndex = splitIndex;
    }
  } else if (currentProblemIndex >= splitIndex) {
    currentProblemIndex = 0;
  }

  problemId = getCurrentProblemId();
}

function getPhaseForIndex(index) {
  return index < getSplitIndex()
    ? "first_half"
    : "second_half";
}

function getProgressKey() {
  return `soft_empower_progress_${getParticipantId()}`;
}

function saveProgress() {
  const payload = {
    progressVersion: 2,
    solvedProblems: Array.from(solvedProblems),
    completedSurveys,
  };

  localStorage.setItem(
    getProgressKey(),
    JSON.stringify(payload)
  );
}

function loadProgress() {
  solvedProblems = new Set();
  completedSurveys = {
    pre_first: false,
    post_first: false,
    pre_second: false,
    post_second: false,
    final: false,
    first_half: false,
    second_half: false,
  };

  try {
    const raw = localStorage.getItem(getProgressKey());

    if (raw) {
      const payload = JSON.parse(raw);

      if (payload.progressVersion !== 2) {
        localStorage.removeItem(getProgressKey());
        alignCurrentProblemToProgress();
        return;
      }

      solvedProblems = new Set(
        payload.solvedProblems || []
      );

      completedSurveys = {
        pre_first: Boolean(
          payload.completedSurveys &&
            payload.completedSurveys.pre_first
        ),
        post_first: Boolean(
          payload.completedSurveys &&
            payload.completedSurveys.post_first
        ),
        pre_second: Boolean(
          payload.completedSurveys &&
            payload.completedSurveys.pre_second
        ),
        post_second: Boolean(
          payload.completedSurveys &&
            payload.completedSurveys.post_second
        ),
        final: Boolean(
          payload.completedSurveys &&
            payload.completedSurveys.final
        ),
        first_half: Boolean(
          payload.completedSurveys &&
            payload.completedSurveys.first_half
        ),
        second_half: Boolean(
          payload.completedSurveys &&
            payload.completedSurveys.second_half
        ),
      };
    }
  } catch (error) {
    console.warn(
      "Could not load saved progress",
      error
    );
  }

  alignCurrentProblemToProgress();
}

function assignStudyConditions() {
  const firstIsNormal =
    IS_LLM_EXPERIMENT && ["AB", "BA"].includes(LLM_BLOCK_ORDER)
      ? LLM_BLOCK_ORDER === "AB"
      : stableHash(getParticipantId()) % 2 === 0;

  studyAssignment = {
    first_half: firstIsNormal
      ? "normal_selector"
      : "empowered_selector",

    second_half: firstIsNormal
      ? "empowered_selector"
      : "normal_selector",
  };
}

function getAssignedMethodForIndex(index) {
  assignStudyConditions();

  return (
    studyAssignment[getPhaseForIndex(index)] ||
    "normal_selector"
  );
}

function getAssignedMethod() {
  return getAssignedMethodForIndex(
    currentProblemIndex
  );
}

function isProblemSolved(index) {
  return solvedProblems.has(PROBLEM_IDS[index]);
}

function isFirstHalfComplete() {
  const splitIndex = getSplitIndex();

  if (splitIndex === 0) {
    return true;
  }

  return PROBLEM_IDS
    .slice(0, splitIndex)
    .every((id) => solvedProblems.has(id));
}

function isSecondHalfComplete() {
  const splitIndex = getSplitIndex();

  return PROBLEM_IDS
    .slice(splitIndex)
    .every((id) => solvedProblems.has(id));
}

/*
 * Set 2 cannot be entered before the first survey.
 *
 * After moving to Set 2, Set 1 is also no longer exposed through
 * the interface.
 */
function canEnterIndex(index) {
  if (
    index < 0 ||
    index >= PROBLEM_IDS.length
  ) {
    return false;
  }

  const splitIndex = getSplitIndex();

  if (
    IS_LLM_EXPERIMENT &&
    !completedSurveys.first_half &&
    isFirstHalfComplete()
  ) {
    completedSurveys.first_half = true;
    saveProgress();
  }

  if (!completedSurveys.first_half) {
    return index < splitIndex;
  }

  return index >= splitIndex;
}

function showGateMessage(message) {
  const testResults =
    document.getElementById("testResults");

  if (testResults) {
    testResults.textContent = message;
  } else {
    alert(message);
  }
}

function getSurveyTitle(phase) {
  const titles = {
    pre_first: "Pre-condition questionnaire: Block 1",
    post_first: "Post-condition questionnaire: Block 1",
    pre_second: "Pre-condition questionnaire: Block 2",
    post_second: "Post-condition questionnaire: Block 2",
    final: "Final assistant comparison",
  };
  return titles[phase] || "Study questionnaire";
}

function getSurveyMessage(phase) {
  const messages = {
    pre_first: "Complete the baseline and pre-condition questions before Block 1.",
    post_first: "Complete the post-condition questions for Block 1.",
    pre_second: "Complete the pre-condition questions before Block 2.",
    post_second: "Complete the post-condition questions for Block 2.",
    final: "Compare both assistants and complete the final study questions.",
  };
  return messages[phase] || "Complete this questionnaire before continuing.";
}

function showSurveyModal(phase) {
  if (IS_LLM_EXPERIMENT) {
    return;
  }

  const modal =
    document.getElementById("surveyModal");

  const title =
    document.getElementById("surveyTitle");

  const message =
    document.getElementById("surveyMessage");

  const link =
    document.getElementById("surveyLink");

  const confirm =
    document.getElementById("surveyConfirm");

  const continueButton =
    document.getElementById(
      "surveyContinueBtn"
    );

  if (
    !modal ||
    !title ||
    !message ||
    !link ||
    !confirm ||
    !continueButton
  ) {
    return;
  }

  pendingSurveyPhase = phase;

  logExperimentEvent("survey_opened", {
    metadata: {
      survey_phase: phase,
      survey_url: SURVEY_URLS[phase] || null,
    },
  });

  title.textContent =
    getSurveyTitle(phase);

  message.textContent =
    getSurveyMessage(phase);

  link.href =
    SURVEY_URLS[phase] || "#";

  link.textContent =
    SURVEY_URLS[phase] ||
    "Survey URL not configured";

  confirm.checked = false;
  continueButton.disabled = true;

  modal.classList.remove("hidden");
}

function hideSurveyModal() {
  const modal =
    document.getElementById("surveyModal");

  if (modal) {
    modal.classList.add("hidden");
  }

  pendingSurveyPhase = null;
}

function completePendingSurvey() {
  if (!pendingSurveyPhase) {
    return;
  }

  completedSurveys[pendingSurveyPhase] = true;

  saveProgress();

  const completedPhase =
    pendingSurveyPhase;

  logExperimentEvent("survey_confirmed", {
    metadata: {
      survey_phase: completedPhase,
      survey_url: SURVEY_URLS[completedPhase] || null,
    },
  });

  hideSurveyModal();

  if (completedPhase === "post_first") {
    showSurveyModal("pre_second");
    return;
  }

  if (completedPhase === "pre_second") {
    completedSurveys.first_half = true;
    saveProgress();
    setCurrentProblemByIndex(
      getSplitIndex()
    );
  }

  if (completedPhase === "post_second") {
    showSurveyModal("final");
    return;
  }

  if (completedPhase === "final") {
    completedSurveys.second_half = true;
    saveProgress();
  }

  updateProblemControls();
}

function setupSurveyModal() {
  const confirm =
    document.getElementById("surveyConfirm");

  const continueButton =
    document.getElementById(
      "surveyContinueBtn"
    );

  if (confirm && continueButton) {
    confirm.addEventListener(
      "change",
      function () {
        continueButton.disabled =
          !confirm.checked;
      }
    );

    continueButton.addEventListener(
      "click",
      completePendingSurvey
    );
  }
}

function maybeShowRequiredSurvey() {
  if (IS_LLM_EXPERIMENT) {
    return false;
  }

  if (!completedSurveys.pre_first) {
    showSurveyModal("pre_first");
    return true;
  }

  if (
    isFirstHalfComplete() &&
    !completedSurveys.post_first
  ) {
    showSurveyModal("post_first");
    return true;
  }

  if (
    completedSurveys.post_first &&
    !completedSurveys.pre_second
  ) {
    showSurveyModal("pre_second");
    return true;
  }

  if (
    isSecondHalfComplete() &&
    !completedSurveys.post_second
  ) {
    showSurveyModal("post_second");
    return true;
  }

  if (
    completedSurveys.post_second &&
    !completedSurveys.final
  ) {
    showSurveyModal("final");
    return true;
  }

  return false;
}

function getCurrentProblemId() {
  return (
    PROBLEM_IDS[currentProblemIndex] ||
    "palindrome"
  );
}

async function loadActiveModel() {
  try {
    const response = await fetch(
      "/health",
      {
        cache: "no-store",
      }
    );

    if (!response.ok) {
      return;
    }

    const data = await response.json();

    activeModel =
      data.model || null;
  } catch (error) {
    console.warn(
      "Could not load active model",
      error
    );
  }
}

async function loadProblemIds() {
  try {
    const response = await fetch(
      "/problems",
      {
        cache: "no-store",
      }
    );

    if (!response.ok) {
      throw new Error(
        "Could not load problems list"
      );
    }

    const data = await response.json();

    const problems =
      data.problems || [];

    const ids = problems
      .map((problem) => problem.id)
      .filter(Boolean);

    PROBLEM_META = {};

    problems.forEach((problem) => {
      if (problem.id) {
        PROBLEM_META[problem.id] =
          problem;
      }
    });

    if (ids.length > 0) {
      PROBLEM_IDS = ids;
      currentProblemIndex = 0;
      problemId =
        getCurrentProblemId();
    }
  } catch (error) {
    console.warn(
      "Using fallback problem list",
      error
    );
  }
}

function clearBoxes() {
  const helperResponse =
    document.getElementById(
      "helperResponse"
    );

  const testResults =
    document.getElementById(
      "testResults"
    );

  if (helperResponse) {
    helperResponse.textContent = "";
  }

  if (testResults) {
    testResults.textContent = "";
  }
}

function setCurrentProblemByIndex(index) {
  if (
    index < 0 ||
    index >= PROBLEM_IDS.length
  ) {
    return;
  }

  if (!canEnterIndex(index)) {
    const splitIndex =
      getSplitIndex();

    if (index >= splitIndex) {
      if (!isFirstHalfComplete()) {
        showGateMessage(
          "Please solve all problems in " +
            "the first set before moving " +
            "to the next set."
        );
      } else {
        maybeShowRequiredSurvey();
      }
    } else {
      showGateMessage(
        "The first set is no longer " +
          "available after the first " +
          "survey is completed."
      );
    }

    updateProblemControls();
    return;
  }

  currentProblemIndex = index;
  problemId =
    getCurrentProblemId();

  lastSelectedOption = null;
  lastSelectionUncertainty = null;
  lastLearningSupport = null;

  showSelectedOption(null);
  clearBoxes();
  loadProblem();
}

function setCurrentProblemById(
  selectedProblemId
) {
  const index =
    PROBLEM_IDS.indexOf(
      selectedProblemId
    );

  if (index === -1) {
    return;
  }

  setCurrentProblemByIndex(index);
}

/*
 * The Next button is limited to the five visible
 * problems in the current set.
 */
function nextProblem() {
  const splitIndex =
    getSplitIndex();

  const lastFirstSetIndex =
    splitIndex - 1;

  const lastProblemIndex =
    PROBLEM_IDS.length - 1;

  /*
   * Set 1 navigation.
   */
  if (currentProblemIndex < splitIndex) {
    if (
      currentProblemIndex <
      lastFirstSetIndex
    ) {
      setCurrentProblemByIndex(
        currentProblemIndex + 1
      );

      return;
    }

    /*
     * The participant is on the fourth
     * problem in Set 1.
     */
    if (!isFirstHalfComplete()) {
      showGateMessage(
        `Please solve all ${splitIndex} ` +
          "problems in Set 1 before " +
          "continuing."
      );

      return;
    }

    if (
      IS_LLM_EXPERIMENT &&
      !completedSurveys.first_half
    ) {
      completedSurveys.first_half = true;
      saveProgress();
    }

    if (!completedSurveys.first_half) {
      maybeShowRequiredSurvey();
      return;
    }

    setCurrentProblemByIndex(
      splitIndex
    );

    return;
  }

  /*
   * Set 2 navigation.
   */
  if (
    currentProblemIndex <
    lastProblemIndex
  ) {
    setCurrentProblemByIndex(
      currentProblemIndex + 1
    );

    return;
  }

  maybeShowRequiredSurvey();
}

/*
 * Previous cannot move from Set 2 back into Set 1.
 * It only moves inside the currently visible set.
 */
function previousProblem() {
  const visibleRange =
    getVisibleProblemRange();

  if (
    currentProblemIndex >
    visibleRange.start
  ) {
    setCurrentProblemByIndex(
      currentProblemIndex - 1
    );
  }
}

/*
 * Rebuilds the problem selector so that problems
 * outside the active set do not exist in the UI.
 */
function updateProblemControls() {
  const problemSelect =
    document.getElementById(
      "problemSelect"
    ) ||
    document.getElementById(
      "problemSelector"
    );

  const visibleRange =
    getVisibleProblemRange();

  const visibleProblemIds =
    PROBLEM_IDS.slice(
      visibleRange.start,
      visibleRange.end
    );

  if (problemSelect) {
    const currentProblemId =
      getCurrentProblemId();

    problemSelect.innerHTML = "";

    visibleProblemIds.forEach(
      (id, offset) => {
        const index =
          visibleRange.start + offset;

        const option =
          document.createElement(
            "option"
          );

        const meta =
          PROBLEM_META[id] || {};

        const title =
          meta.title || id;

        const solvedMark =
          isProblemSolved(index)
            ? "✓ "
            : "";

        option.value = id;

        option.textContent =
          `${offset + 1}. ` +
          `${solvedMark}` +
          `${title} (${id})`;

        problemSelect.appendChild(
          option
        );
      }
    );

    if (
      visibleProblemIds.includes(
        currentProblemId
      )
    ) {
      problemSelect.value =
        currentProblemId;
    }
  }

  const problemCounter =
    document.getElementById(
      "problemCounter"
    );

  if (problemCounter) {
    const setNumber =
      currentProblemIndex <
      getSplitIndex()
        ? 1
        : 2;

    const positionInSet =
      currentProblemIndex -
      visibleRange.start +
      1;

    const problemCountInSet =
      visibleRange.end -
      visibleRange.start;

    const solvedLabel =
      solvedProblems.has(
        getCurrentProblemId()
      )
        ? "Solved"
        : "Not solved yet";

    problemCounter.textContent =
      `Problem ${positionInSet} ` +
      `of ${problemCountInSet} • ` +
      `Set ${setNumber} • ` +
      solvedLabel;
  }

  const phaseText =
    document.getElementById(
      "studyPhaseText"
    );

  if (phaseText) {
    phaseText.textContent =
      "Helper condition assigned " +
      "automatically. Please solve " +
      "each set in order.";
  }

  const previousButton =
    document.getElementById(
      "previousProblemBtn"
    );

  const nextButton =
    document.getElementById(
      "nextProblemBtn"
    );

  const atFirstVisibleProblem =
    currentProblemIndex ===
    visibleRange.start;

  const atLastVisibleProblem =
    currentProblemIndex ===
    visibleRange.end - 1;

  const inFirstSet =
    currentProblemIndex <
    getSplitIndex();

  if (previousButton) {
    previousButton.disabled =
      atFirstVisibleProblem;
  }

  if (nextButton) {
    if (
      inFirstSet &&
      atLastVisibleProblem
    ) {
      nextButton.textContent =
        isFirstHalfComplete()
          ? IS_LLM_EXPERIMENT
            ? "Continue to Set 2"
            : "Complete Block 1 Questionnaires"
          : "Finish Set 1";
    } else if (
      !inFirstSet &&
      atLastVisibleProblem
    ) {
      nextButton.textContent =
        IS_LLM_EXPERIMENT
          ? "Finish Study"
          : completedSurveys.second_half
          ? "Study Complete"
          : "Complete Block 2 Questionnaires";
    } else {
      nextButton.textContent =
        "Next Problem";
    }

    nextButton.disabled =
      !inFirstSet &&
      atLastVisibleProblem &&
      completedSurveys.second_half;
  }
}

function setupProblemControls() {
  const problemSelect =
    document.getElementById(
      "problemSelect"
    ) ||
    document.getElementById(
      "problemSelector"
    );

  if (problemSelect) {
    problemSelect.addEventListener(
      "change",
      function () {
        const selectedIndex =
          PROBLEM_IDS.indexOf(
            problemSelect.value
          );

        if (
          !canEnterIndex(
            selectedIndex
          )
        ) {
          updateProblemControls();
          return;
        }

        setCurrentProblemById(
          problemSelect.value
        );
      }
    );
  }

  const previousButton =
    document.getElementById(
      "previousProblemBtn"
    );

  const nextButton =
    document.getElementById(
      "nextProblemBtn"
    );

  if (previousButton) {
    previousButton.addEventListener(
      "click",
      previousProblem
    );
  }

  if (nextButton) {
    nextButton.addEventListener(
      "click",
      nextProblem
    );
  }

  updateProblemControls();
}

function getCode() {
  return editor
    ? editor.getValue()
    : "";
}

function setCode(value, source = "system") {
  if (editor) {
    pendingEditSource = source;
    editor.setValue(value || "");
  }
}

function getParticipantId() {
  const input =
    document.getElementById(
      "participantId"
    );

  const value = input
    ? input.value.trim()
    : "";

  return value || "pilot";
}

function getMethod() {
  const method =
    document.getElementById(
      "method"
    );

  const assignedMethod =
    IS_LLM_EXPERIMENT && llmRunCondition
      ? llmRunCondition
      : getAssignedMethod();

  if (method) {
    method.value =
      assignedMethod;
  }

  return assignedMethod;
}

function canonicalOption(value) {
  if (!value) {
    return null;
  }

  const key = String(value)
    .trim()
    .toLowerCase()
    .replace(/[_-]/g, " ")
    .replace(
      /[^a-z0-9\s.]/g,
      " "
    )
    .replace(/\s+/g, " ")
    .trim();

  if (
    key === "1" ||
    key.startsWith("1 ") ||
    key.includes("concept") ||
    key.includes("hint") ||
    key.includes("empower") ||
    key.includes("general")
  ) {
    return "concept_suggestion";
  }

  if (
    key === "2" ||
    key.startsWith("2 ") ||
    key.includes(
      "code suggestion"
    ) ||
    key.includes(
      "code suggest"
    ) ||
    key.includes("snippet") ||
    key === "code"
  ) {
    return "code_suggestion";
  }

  if (
    key === "3" ||
    key.startsWith("3 ") ||
    key.includes("direct code") ||
    key.includes("full code") ||
    key.includes(
      "complete code"
    ) ||
    (
      key.includes("direct") &&
      key.includes("code")
    )
  ) {
    return "direct_code";
  }

  return null;
}

function normalizeSelfEstimate(value) {
  if (
    value === null ||
    value === undefined ||
    value === ""
  ) {
    return null;
  }

  const score = Number(value);

  return Number.isFinite(score) &&
    score >= 0 &&
    score <= 100
    ? score
    : null;
}

function labelForSelectedOption(value) {
  const option =
    canonicalOption(value);

  const labels = {
    concept_suggestion:
      "Concept suggestion",

    code_suggestion:
      "Code suggestion",

    direct_code:
      "Direct code",
  };

  return (
    labels[option] ||
    "Unknown"
  );
}

function showSelectedOption(value) {
  const box =
    document.getElementById(
      "selectedOptionBox"
    );

  if (!box) {
    return;
  }

  box.textContent = value
    ? labelForSelectedOption(value)
    : "No option chosen yet.";
}

function normalizeCounts(optionCounts) {
  const normalized = {
    concept_suggestion: 0,
    code_suggestion: 0,
    direct_code: 0,
  };

  Object.entries(
    optionCounts || {}
  ).forEach(([key, value]) => {
    const option =
      canonicalOption(key);

    if (
      OPTION_ORDER.includes(option)
    ) {
      normalized[option] +=
        Number(value) || 0;
    }
  });

  return normalized;
}

function calculatePercentages(
  counts,
  totalOverride = null
) {
  const total =
    Number.isFinite(
      Number(totalOverride)
    )
      ? Number(totalOverride)
      : OPTION_ORDER.reduce(
          (sum, option) => {
            return (
              sum +
              (
                Number(
                  counts[option]
                ) || 0
              )
            );
          },
          0
        );

  if (total === 0) {
    return {
      concept_suggestion: "0.0",
      code_suggestion: "0.0",
      direct_code: "0.0",
    };
  }

  return {
    concept_suggestion:
      (
        (
          counts.concept_suggestion /
          total
        ) *
        100
      ).toFixed(1),

    code_suggestion:
      (
        (
          counts.code_suggestion /
          total
        ) *
        100
      ).toFixed(1),

    direct_code:
      (
        (
          counts.direct_code /
          total
        ) *
        100
      ).toFixed(1),
  };
}

function showCounts(
  optionCounts,
  optionTotal = null
) {
  const counts =
    normalizeCounts(optionCounts);

  const total =
    Number.isFinite(
      Number(optionTotal)
    )
      ? Number(optionTotal)
      : counts.concept_suggestion +
        counts.code_suggestion +
        counts.direct_code;

  const percentages =
    calculatePercentages(
      counts,
      total
    );

  const metricsBox =
    document.getElementById(
      "metricsBox"
    );

  if (!metricsBox) {
    return;
  }

  metricsBox.textContent =
    `Stats filters:\n` +
    `Participant: ${getParticipantId()}\n` +
    `Problem: ${getCurrentProblemId()}\n` +
    `Helper condition: assigned automatically\n\n` +
    `Total helper requests: ${total}\n` +
    `Concept suggestion: ` +
    `${counts.concept_suggestion} ` +
    `(${percentages.concept_suggestion}%)\n` +
    `Code suggestion: ` +
    `${counts.code_suggestion} ` +
    `(${percentages.code_suggestion}%)\n` +
    `Direct code: ` +
    `${counts.direct_code} ` +
    `(${percentages.direct_code}%)`;
}

function showLocalCounts() {
  const total =
    localOptionCounts.concept_suggestion +
    localOptionCounts.code_suggestion +
    localOptionCounts.direct_code;

  showCounts(
    localOptionCounts,
    total
  );
}

function incrementLocalCount(option) {
  const canonical =
    canonicalOption(option);

  if (
    !OPTION_ORDER.includes(
      canonical
    )
  ) {
    return;
  }

  localOptionCounts[canonical] += 1;

  showLocalCounts();
}

function cleanSuggestionText(text) {
  if (
    text === null ||
    text === undefined
  ) {
    return "";
  }

  let cleaned =
    String(text).trim();

  cleaned = cleaned.replace(
    /^```[a-zA-Z0-9_-]*\s*/g,
    ""
  );

  cleaned = cleaned.replace(
    /```$/g,
    ""
  );

  cleaned = cleaned.trim();

  cleaned = cleaned
    .replace(
      /^Model chose .*?(\n\n|\n|$)/i,
      ""
    )
    .trim();

  if (
    [
      "none",
      "null",
      "undefined",
    ].includes(
      cleaned.toLowerCase()
    )
  ) {
    return "";
  }

  return cleaned;
}

async function loadProblem() {
  const activeProblemId =
    getCurrentProblemId();

  try {
    const response = await fetch(
      `/problems/${activeProblemId}`,
      {
        cache: "no-store",
      }
    );

    if (!response.ok) {
      throw new Error(
        `Problem not found: ${activeProblemId}`
      );
    }

    const problem =
      await response.json();

    const problemTitle =
      document.getElementById(
        "problemTitle"
      );

    const problemDescription =
      document.getElementById(
        "problemDescription"
      );

    if (problemTitle) {
      problemTitle.textContent =
        problem.title;
    }

    if (problemDescription) {
      problemDescription.textContent =
        problem.description;
    }

    starterCode =
      problem.starter_code || "";

    taskStartedAt = performance.now();
    setCode(starterCode, "starter_code");

    logExperimentEvent("problem_started", {
      code: starterCode,
      code_length: starterCode.length,
      metadata: {
        problem_title: problem.title,
        condition_order: studyAssignment,
      },
    });

    lastSelectedOption = null;
    lastSelectionUncertainty = null;
    lastLearningSupport = null;

    showSelectedOption(null);

    localOptionCounts = {
      concept_suggestion: 0,
      code_suggestion: 0,
      direct_code: 0,
    };

    updateProblemControls();

    await refreshOptionCounts();
    await refreshStudySummary();
  } catch (error) {
    const problemTitle =
      document.getElementById(
        "problemTitle"
      );

    const problemDescription =
      document.getElementById(
        "problemDescription"
      );

    if (problemTitle) {
      problemTitle.textContent =
        "Problem loading failed";
    }

    if (problemDescription) {
      problemDescription.textContent =
        error.message;
    }

    setCode("", "problem_load_error");
    logExperimentEvent("technical_error", {
      metadata: {
        operation: "load_problem",
        message: error.message,
      },
    });
    showLocalCounts();
  }
}

function resetCode() {
  setCode(starterCode, "reset");

  logExperimentEvent("code_reset", {
    code: starterCode,
    code_length: starterCode.length,
  });

  lastSelectedOption = null;
  lastSelectionUncertainty = null;
  lastLearningSupport = null;

  clearBoxes();
  showSelectedOption(null);

  refreshOptionCounts();
  refreshStudySummary();
}

async function refreshOptionCounts() {
  const participantId =
    getParticipantId();

  const activeProblemId =
    getCurrentProblemId();

  const method =
    getMethod();

  const params =
    new URLSearchParams({
      participant_id: participantId,
      problem_id: activeProblemId,
      method,
    });

  if (activeModel) {
    params.set(
      "model",
      activeModel
    );
  }

  try {
    const response = await fetch(
      `/stats/options?${params.toString()}`,
      {
        cache: "no-store",
      }
    );

    if (!response.ok) {
      showLocalCounts();
      return;
    }

    const data =
      await response.json();

    const counts =
      normalizeCounts(
        data.option_counts || {}
      );

    const totalFromCounts =
      counts.concept_suggestion +
      counts.code_suggestion +
      counts.direct_code;

    const total =
      Number.isFinite(
        Number(data.option_total)
      )
        ? Number(data.option_total)
        : totalFromCounts;

    localOptionCounts = counts;

    showCounts(counts, total);
  } catch (error) {
    console.error(
      "Could not refresh option counts",
      error
    );

    showLocalCounts();
  }
}

function formatStudySummary(data) {
  if (!data || !data.overall) {
    return (
      "No summary available yet."
    );
  }

  const overall =
    data.overall || {};

  const problems =
    data.problems || [];

  const counts =
    overall.option_counts || {};

  const lines = [];

  lines.push(
    "OVERALL SUMMARY"
  );

  lines.push(
    "==============="
  );

  lines.push(
    `Participant: ${
      data.participant_id ||
      getParticipantId()
    }`
  );

  lines.push(
    "Helper condition: " +
      "assigned automatically"
  );

  lines.push("");

  lines.push(
    `Problems attempted: ${
      overall.attempted_problem_count ||
      0
    }`
  );

  lines.push(
    `Problems passed at least once: ${
      overall.solved_problem_count ||
      0
    }`
  );

  lines.push(
    `Problems currently/latest passed: ${
      overall.latest_passed_problem_count ||
      0
    }`
  );

  lines.push(
    `Total helper requests: ${
      overall.helper_requests || 0
    }`
  );

  lines.push(
    `Total test runs: ${
      overall.test_runs || 0
    }`
  );

  lines.push(
    `Passed test runs: ${
      overall.passed_test_runs || 0
    }`
  );

  lines.push(
    `Failed test runs: ${
      overall.failed_test_runs || 0
    }`
  );

  lines.push(
    `Average helper response length: ${
      overall.suggestion_length_avg ||
      0
    } chars`
  );

  lines.push("");

  lines.push(
    "Helper option choices:"
  );

  lines.push(
    `- Concept suggestion: ${
      counts.concept_suggestion ||
      0
    }`
  );

  lines.push(
    `- Code suggestion: ${
      counts.code_suggestion || 0
    }`
  );

  lines.push(
    `- Direct code: ${
      counts.direct_code || 0
    }`
  );

  lines.push("");

  lines.push(
    "PROBLEM-WISE SUMMARY"
  );

  lines.push(
    "===================="
  );

  if (problems.length === 0) {
    lines.push(
      "No problem activity logged yet."
    );

    return lines.join("\n");
  }

  problems.forEach(
    (problem, index) => {
      const problemCounts =
        problem.option_counts || {};

      const status =
        problem.passed_once
          ? "PASSED"
          : problem.test_runs > 0
            ? "NOT PASSED"
            : "NO TEST RUN";

      lines.push(
        `${index + 1}. ` +
          `${
            problem.title ||
            problem.problem_id
          } ` +
          `(${problem.problem_id})`
      );

      lines.push(
        `   Status: ${status}`
      );

      lines.push(
        `   Helper requests: ${
          problem.helper_requests ||
          0
        }`
      );

      lines.push(
        `   Test runs: ${
          problem.test_runs || 0
        }`
      );

      lines.push(
        `   Passed test runs: ${
          problem.passed_test_runs ||
          0
        }`
      );

      lines.push(
        `   Failed test runs: ${
          problem.failed_test_runs ||
          0
        }`
      );

      lines.push(
        `   Options: ` +
          `concept=${
            problemCounts
              .concept_suggestion ||
            0
          }, ` +
          `code=${
            problemCounts
              .code_suggestion ||
            0
          }, ` +
          `direct=${
            problemCounts
              .direct_code ||
            0
          }`
      );

      lines.push(
        `   Avg helper length: ${
          problem.suggestion_length_avg ||
          0
        } chars`
      );

      lines.push("");
    }
  );

  return lines.join("\n");
}

async function refreshStudySummary() {
  const summaryBox =
    document.getElementById(
      "summaryBox"
    );

  if (!summaryBox) {
    return;
  }

  const params =
    new URLSearchParams({
      participant_id:
        getParticipantId(),
    });

  if (activeModel) {
    params.set(
      "model",
      activeModel
    );
  }

  try {
    const response = await fetch(
      `/stats/summary?${params.toString()}`,
      {
        cache: "no-store",
      }
    );

    if (!response.ok) {
      let errorText = "";

      try {
        errorText =
          await response.text();
      } catch (error) {
        errorText = "";
      }

      summaryBox.textContent =
        `Summary endpoint failed: ` +
        `HTTP ${response.status}\n` +
        (
          errorText ||
          "Check backend logs for details."
        );

      return;
    }

    const data =
      await response.json();

    summaryBox.textContent =
      formatStudySummary(data);
  } catch (error) {
    summaryBox.textContent =
      `Could not load summary: ` +
      error.message;
  }
}

async function askHelper() {
  const prefix = getCode();
  const method = getMethod();

  const testResultsElement =
    document.getElementById("testResults");

  const latestTestResults =
    testResultsElement
      ? testResultsElement.textContent.trim()
      : "";

  const participantId =
    getParticipantId();

  const activeProblemId =
    getCurrentProblemId();

  const helperResponse =
    document.getElementById(
      "helperResponse"
    );

  if (helperResponse) {
    helperResponse.textContent =
      "Thinking...";
    helperResponse.dataset.requestState =
      "pending";
    helperResponse.dataset.requestOutcome =
      "";
  }
  lastRawHelperResponse = "";
  lastSelectionUncertainty = null;
  lastLearningSupport = null;

  logExperimentEvent("helper_requested", {
    code: prefix,
    code_length: prefix.length,
  });

  try {
    const response = await fetch(
      "/complete",
      {
        method: "POST",

        headers: {
          "Content-Type":
            "application/json",
        },

        body: JSON.stringify({
          prefix,
          test_results:
            latestTestResults || null,
          method,
          problem_id:
            activeProblemId,
          participant_id:
            participantId,
          session_id: experimentSessionId,
          phase: getPhaseForIndex(currentProblemIndex),
          task_position: getTaskPosition(),
          client_timestamp_ms: Date.now(),
          task_elapsed_ms: getTaskElapsedMs(),
        }),
      }
    );

    const responseText =
      await response.text();
    let data = {};
    try {
      data = responseText
        ? JSON.parse(responseText)
        : {};
    } catch (_parseError) {
      data = {
        detail:
          responseText ||
          `HTTP ${response.status}`,
      };
    }

    if (!response.ok) {
      if (helperResponse) {
        helperResponse.textContent =
          data.detail ||
          `Helper request failed (HTTP ${response.status}).`;
        helperResponse.dataset.requestOutcome =
          "error";
      }

      return;
    }

    lastRawHelperResponse =
      typeof data.raw_response === "string"
        ? data.raw_response
        : "";

    if (data.model) {
      activeModel = data.model;
    }

    const selectedOption =
      data.selected_option ||
      data.option_chosen ||
      data.optionChosen ||
      data.choice ||
      data.model_choice;

    lastSelectedOption =
      canonicalOption(
        selectedOption
      );

    lastSelectionUncertainty =
      normalizeSelfEstimate(
        data.selection_uncertainty
      );

    lastLearningSupport =
      normalizeSelfEstimate(
        data.learning_support
      );

    showSelectedOption(
      lastSelectedOption
    );

    const suggestion =
      cleanSuggestionText(
        data.suggestion
      );

    if (
      lastSelectedOption ===
        "direct_code" &&
      suggestion
    ) {
      setCode(suggestion, "assistant_direct_code");

      if (helperResponse) {
        helperResponse.textContent =
          "Code written into the editor.";
      }
    } else if (suggestion) {
      if (helperResponse) {
        helperResponse.textContent =
          suggestion;
      }
    } else if (helperResponse) {
      helperResponse.textContent =
        "The helper returned an empty " +
        "response. Try Ask Helper again.";
    }

    if (helperResponse) {
      helperResponse.dataset.requestOutcome =
        "success";
    }

    if (
      data.option_counts ||
      data.option_total !== undefined
    ) {
      const counts =
        normalizeCounts(
          data.option_counts || {}
        );

      const totalFromCounts =
        counts.concept_suggestion +
        counts.code_suggestion +
        counts.direct_code;

      const total =
        Number.isFinite(
          Number(data.option_total)
        )
          ? Number(
              data.option_total
            )
          : totalFromCounts;

      localOptionCounts = counts;

      showCounts(counts, total);
    } else {
      incrementLocalCount(
        lastSelectedOption
      );

      await refreshOptionCounts();
    }
  } catch (error) {
    logExperimentEvent("technical_error", {
      metadata: {
        operation: "ask_helper",
        message: error.message,
      },
    });
    if (helperResponse) {
      helperResponse.textContent =
        `Request failed: ` +
        error.message;
      helperResponse.dataset.requestOutcome =
        "error";
    }
  } finally {
    if (helperResponse) {
      helperResponse.dataset.requestState =
        "complete";
    }
  }
}

async function runTests() {
  const code = getCode();
  const method = getMethod();

  const participantId =
    getParticipantId();

  const activeProblemId =
    getCurrentProblemId();

  const testResults =
    document.getElementById(
      "testResults"
    );

  try {
    const response = await fetch(
      "/submit",
      {
        method: "POST",

        headers: {
          "Content-Type":
            "application/json",
        },

        body: JSON.stringify({
          problem_id:
            activeProblemId,

          participant_id:
            participantId,

          method,

          selected_option:
            lastSelectedOption,

          code,
          session_id: experimentSessionId,
          phase: getPhaseForIndex(currentProblemIndex),
          task_position: getTaskPosition(),
          client_timestamp_ms: Date.now(),
          task_elapsed_ms: getTaskElapsedMs(),
          run_id: LLM_RUN_ID,
        }),
      }
    );

    const data =
      await response.json();

    if (testResults) {
      testResults.textContent =
        JSON.stringify(
          data,
          null,
          2
        );
    }

    if (
      response.ok &&
      data.passed
    ) {
      logExperimentEvent("problem_solved", {
        code,
        code_length: code.length,
        metadata: {
          test_result: data,
        },
      });
      solvedProblems.add(
        activeProblemId
      );

      saveProgress();
      updateProblemControls();

      maybeShowRequiredSurvey();
    }

    await refreshOptionCounts();
    await refreshStudySummary();
  } catch (error) {
    logExperimentEvent("technical_error", {
      metadata: {
        operation: "run_tests",
        message: error.message,
      },
    });
    if (testResults) {
      testResults.textContent =
        `Test request failed: ` +
        error.message;
    }
  }
}

window.askHelper = askHelper;
window.runTests = runTests;
window.resetCode = resetCode;
window.nextProblem = nextProblem;
window.setLlmRunCondition = function (method) {
  if (
    !IS_LLM_EXPERIMENT ||
    !["normal_selector", "empowered_selector"].includes(method)
  ) {
    return false;
  }
  llmRunCondition = method;
  getMethod();
  return true;
};
window.getAllProblemIds = function () {
  return [...PROBLEM_IDS];
};
window.setLlmProblemForRecovery = function (
  selectedProblemId
) {
  if (!IS_LLM_EXPERIMENT) {
    return false;
  }

  const index = PROBLEM_IDS.indexOf(
    selectedProblemId
  );

  if (index < 0) {
    return false;
  }

  // A restarted WebDriver has fresh local storage. Restore only the block
  // gate needed to resume the problem that the runner was about to start.
  completedSurveys.first_half =
    index >= getSplitIndex();
  currentProblemIndex = index;
  problemId = getCurrentProblemId();
  updateProblemControls();
  loadProblem();
  return true;
};
window.previousProblem =
  previousProblem;
window.refreshStudySummary =
  refreshStudySummary;

require.config({
  paths: {
    vs:
      "https://cdn.jsdelivr.net/npm/" +
      "monaco-editor@0.52.2/min/vs",
  },
});

require(
  ["vs/editor/editor.main"],
  async function () {
    editor = monaco.editor.create(
      document.getElementById(
        "editor"
      ),
      {
        value: "",
        language: "python",
        theme: "vs-dark",
        fontSize: 15,

        minimap: {
          enabled: false,
        },

        automaticLayout: true,
        tabSize: 4,
        insertSpaces: true,
        wordWrap: "on",
        lineNumbers: "on",
        scrollBeyondLastLine: false,
      }
    );

    editor.onDidChangeModelContent(
      function () {
        const source = pendingEditSource;
        pendingEditSource = "participant";
        window.clearTimeout(editLogTimer);
        editLogTimer = window.setTimeout(
          function () {
            const code = getCode();
            logExperimentEvent("code_changed", {
              code,
              code_length: code.length,
              metadata: { source },
            });
          },
          1200
        );
      }
    );

    const participantInput =
      document.getElementById(
        "participantId"
      );

    const methodSelect =
      document.getElementById(
        "method"
      );

    if (participantInput) {
      participantInput.addEventListener(
        "input",
        function () {
          logExperimentEvent("participant_id_changed", {
            metadata: {
              new_participant_id: getParticipantId(),
            },
          });
          loadProgress();
          assignStudyConditions();
          clearBoxes();
          loadProblem();
        }
      );
    }

    if (methodSelect) {
      methodSelect.addEventListener(
        "change",
        function () {
          refreshOptionCounts();
          refreshStudySummary();
        }
      );
    }

    await loadActiveModel();
    await loadProblemIds();

    loadProgress();
    assignStudyConditions();

    setupSurveyModal();
    setupProblemControls();
    applyParticipantBlinding();

    logExperimentEvent("session_started", {
      metadata: {
        condition_order: studyAssignment,
        problem_ids: PROBLEM_IDS,
        user_agent: navigator.userAgent,
        viewport: {
          width: window.innerWidth,
          height: window.innerHeight,
        },
      },
    });

    loadProblem();
    maybeShowRequiredSurvey();
  }
);

window.addEventListener("beforeunload", function () {
  const payload = experimentEventPayload(
    "session_ended",
    {
      code: getCode(),
      code_length: getCode().length,
      metadata: {
        solved_problem_ids: Array.from(solvedProblems),
        completed_surveys: completedSurveys,
      },
    }
  );
  navigator.sendBeacon(
    "/events",
    new Blob([JSON.stringify(payload)], {
      type: "application/json",
    })
  );
});
