"use strict";

// ===== State =====
const state = {
  allQuestions: [],
  questions: [],
  currentIndex: 0,
  correctCount: 0,
  wrongNumbers: [],
  selectedAnswers: new Set(),
  answered: false,
};

// ===== DOM Elements =====
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

const screens = {
  start: $("#screen-start"),
  quiz: $("#screen-quiz"),
  result: $("#screen-result"),
};

// ===== Init =====
async function init() {
  const res = await fetch("questions.json");
  state.allQuestions = await res.json();
  $("#total-count").textContent = state.allQuestions.length;

  bindStartScreen();
}

// ===== Screen Navigation =====
function showScreen(name) {
  Object.values(screens).forEach((s) => s.classList.remove("active"));
  screens[name].classList.add("active");
  window.scrollTo(0, 0);
}

// ===== Start Screen =====
function bindStartScreen() {
  // Mode selection
  $$(".mode-option").forEach((opt) => {
    opt.addEventListener("click", () => {
      $$(".mode-option").forEach((o) => o.classList.remove("selected"));
      opt.classList.add("selected");
      opt.querySelector("input").checked = true;

      // Show/hide mode-specific inputs
      $("#input-start").classList.add("hidden");
      $("#input-range").classList.add("hidden");
      $("#start-error").classList.add("hidden");

      const mode = opt.dataset.mode;
      if (mode === "start") $("#input-start").classList.remove("hidden");
      if (mode === "range") $("#input-range").classList.remove("hidden");

      // Auto-check shuffle for random mode
      if (mode === "random") {
        $("#opt-shuffle").checked = true;
        $("#opt-shuffle").disabled = true;
      } else {
        $("#opt-shuffle").disabled = false;
      }
    });
  });

  // Start button
  $("#btn-start").addEventListener("click", startQuiz);
}

function getSelectedMode() {
  const checked = document.querySelector('input[name="mode"]:checked');
  return checked ? checked.value : "all";
}

function startQuiz() {
  const mode = getSelectedMode();
  const shuffle = $("#opt-shuffle").checked;
  const countVal = $("#opt-count").value;
  const maxCount = countVal ? parseInt(countVal, 10) : null;

  let questions = [...state.allQuestions];

  // Apply mode filter
  if (mode === "retry") {
    const wrongNums = loadWrongLog();
    if (wrongNums.length === 0) {
      showError("저장된 오답이 없습니다.");
      return;
    }
    const wrongSet = new Set(wrongNums);
    questions = questions.filter((q) => wrongSet.has(q.number));
  } else if (mode === "start") {
    const startNum = parseInt($("#start-number").value, 10);
    if (!startNum || startNum < 1) {
      showError("시작 번호를 입력하세요.");
      return;
    }
    questions = questions.filter((q) => q.number >= startNum);
    if (questions.length === 0) {
      showError("해당 범위에 문제가 없습니다.");
      return;
    }
  } else if (mode === "range") {
    const from = parseInt($("#range-from").value, 10);
    const to = parseInt($("#range-to").value, 10);
    if (!from || !to || from < 1 || to < from) {
      showError("올바른 범위를 입력하세요.");
      return;
    }
    questions = questions.filter((q) => q.number >= from && q.number <= to);
    if (questions.length === 0) {
      showError("해당 범위에 문제가 없습니다.");
      return;
    }
  }

  // Shuffle
  if (shuffle || mode === "random") {
    shuffleArray(questions);
  }

  // Max count
  if (maxCount && maxCount > 0) {
    questions = questions.slice(0, maxCount);
  }

  if (questions.length === 0) {
    showError("출제할 문제가 없습니다.");
    return;
  }

  // Set state
  state.questions = questions;
  state.currentIndex = 0;
  state.correctCount = 0;
  state.wrongNumbers = [];

  showScreen("quiz");
  renderQuestion();
}

function showError(msg) {
  const el = $("#start-error");
  el.textContent = msg;
  el.classList.remove("hidden");
}

// ===== Quiz Screen =====
function renderQuestion() {
  const q = state.questions[state.currentIndex];
  const idx = state.currentIndex + 1;
  const total = state.questions.length;

  state.selectedAnswers.clear();
  state.answered = false;

  // Header
  $("#q-number").textContent = `Q${q.number}`;
  $("#q-progress").textContent = `${idx} / ${total}`;
  $("#progress-fill").style.width = `${((idx - 1) / total) * 100}%`;

  // Multi tag
  const multiTag = $("#q-multi-tag");
  if (q.multiple) {
    multiTag.textContent = `${q.answers.length}개 선택`;
    multiTag.classList.remove("hidden");
  } else {
    multiTag.classList.add("hidden");
  }

  // Question text
  $("#q-question").textContent = q.question;

  // Choices
  const container = $("#q-choices");
  container.innerHTML = "";

  const sortedKeys = Object.keys(q.choices).sort();
  for (const key of sortedKeys) {
    const btn = document.createElement("button");
    btn.className = "choice-btn";
    btn.dataset.key = key;
    btn.innerHTML = `<span class="choice-key">${key}</span><span class="choice-text">${q.choices[key]}</span>`;
    btn.addEventListener("click", () => onChoiceClick(btn, q));
    container.appendChild(btn);
  }

  // Hide feedback and actions
  $("#q-feedback").classList.add("hidden");
  $("#q-actions").classList.add("hidden");
  $("#btn-submit").classList.add("hidden");

  // Show submit button for multiple choice
  if (q.multiple) {
    $("#btn-submit").classList.remove("hidden");
    $("#btn-submit").onclick = () => submitAnswer(q);
  }
}

function onChoiceClick(btn, q) {
  if (state.answered) return;

  const key = btn.dataset.key;

  if (q.multiple) {
    // Toggle selection
    if (state.selectedAnswers.has(key)) {
      state.selectedAnswers.delete(key);
      btn.classList.remove("selected");
    } else {
      state.selectedAnswers.add(key);
      btn.classList.add("selected");
    }
  } else {
    // Single choice — select and submit immediately
    $$(".choice-btn").forEach((b) => b.classList.remove("selected"));
    btn.classList.add("selected");
    state.selectedAnswers.clear();
    state.selectedAnswers.add(key);
    submitAnswer(q);
  }
}

function submitAnswer(q) {
  if (state.answered) return;

  const userAnswers = [...state.selectedAnswers].sort();

  if (q.multiple && userAnswers.length !== q.answers.length) {
    // Flash the submit button or show hint
    $("#btn-submit").textContent = `${q.answers.length}개를 선택하세요`;
    setTimeout(() => {
      $("#btn-submit").textContent = "확인";
    }, 1500);
    return;
  }

  state.answered = true;
  const correct = arraysEqual(userAnswers, q.answers);
  const answerSet = new Set(q.answers);

  // Update score
  if (correct) {
    state.correctCount++;
  } else {
    state.wrongNumbers.push(q.number);
  }

  // Disable all buttons and show correct/wrong
  $$(".choice-btn").forEach((btn) => {
    btn.classList.add("disabled");
    const key = btn.dataset.key;

    if (answerSet.has(key)) {
      btn.classList.add("correct");
    } else if (state.selectedAnswers.has(key)) {
      btn.classList.add("wrong");
    } else {
      btn.classList.add("dim");
    }
  });

  // Feedback
  const feedback = $("#q-feedback");
  feedback.classList.remove("hidden", "correct", "wrong");
  if (correct) {
    feedback.classList.add("correct");
    feedback.textContent = `✓ 정답입니다!  →  ${q.answers.join(", ")}`;
  } else {
    feedback.classList.add("wrong");
    feedback.textContent = `✗ 오답입니다.  정답: ${q.answers.join(", ")}`;
  }

  // Hide submit, show actions
  $("#btn-submit").classList.add("hidden");
  const actions = $("#q-actions");
  actions.classList.remove("hidden");

  // Update progress bar
  const total = state.questions.length;
  const idx = state.currentIndex + 1;
  $("#progress-fill").style.width = `${(idx / total) * 100}%`;

  // Next or finish
  const btnNext = $("#btn-next");
  if (state.currentIndex >= state.questions.length - 1) {
    btnNext.textContent = "결과 보기";
  } else {
    btnNext.textContent = "다음 문제";
  }

  btnNext.onclick = () => {
    if (state.currentIndex >= state.questions.length - 1) {
      showResult();
    } else {
      state.currentIndex++;
      renderQuestion();
    }
  };

  $("#btn-quit").onclick = () => showResult();
}

// ===== Result Screen =====
function showResult() {
  const total = state.currentIndex + (state.answered ? 1 : 0);
  const correct = state.correctCount;
  const wrong = total - correct;
  const pct = total > 0 ? (correct / total) * 100 : 0;

  $("#r-total").textContent = total;
  $("#r-correct").textContent = correct;
  $("#r-wrong").textContent = wrong;

  const pctEl = $("#r-percent");
  pctEl.textContent = `${pct.toFixed(1)}%`;
  pctEl.style.color =
    pct >= 70 ? "var(--green)" : pct >= 50 ? "var(--yellow)" : "var(--red)";

  // Wrong list
  const wrongListEl = $("#r-wrong-list");
  if (state.wrongNumbers.length > 0) {
    wrongListEl.classList.remove("hidden");
    $("#r-wrong-numbers").textContent = state.wrongNumbers
      .sort((a, b) => a - b)
      .join(", ");
    saveWrongLog(state.wrongNumbers);

    // Show retry button
    $("#btn-retry-wrong").classList.remove("hidden");
    $("#btn-retry-wrong").onclick = () => {
      const wrongSet = new Set(state.wrongNumbers);
      state.questions = state.allQuestions.filter((q) => wrongSet.has(q.number));
      shuffleArray(state.questions);
      state.currentIndex = 0;
      state.correctCount = 0;
      state.wrongNumbers = [];
      showScreen("quiz");
      renderQuestion();
    };
  } else {
    wrongListEl.classList.add("hidden");
    $("#btn-retry-wrong").classList.add("hidden");
  }

  // Home button
  $("#btn-home").onclick = () => {
    showScreen("start");
  };

  showScreen("result");
}

// ===== LocalStorage =====
function loadWrongLog() {
  try {
    const data = localStorage.getItem("aws-saa-wrong");
    return data ? JSON.parse(data) : [];
  } catch {
    return [];
  }
}

function saveWrongLog(wrongNumbers) {
  const existing = loadWrongLog();
  const merged = [...new Set([...existing, ...wrongNumbers])].sort(
    (a, b) => a - b
  );
  localStorage.setItem("aws-saa-wrong", JSON.stringify(merged));
}

// ===== Utilities =====
function shuffleArray(arr) {
  for (let i = arr.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [arr[i], arr[j]] = [arr[j], arr[i]];
  }
}

function arraysEqual(a, b) {
  if (a.length !== b.length) return false;
  for (let i = 0; i < a.length; i++) {
    if (a[i] !== b[i]) return false;
  }
  return true;
}

// ===== Boot =====
init();
