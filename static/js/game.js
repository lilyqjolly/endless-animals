/* ============================================================
   game.js — Bracket-style voting: winner stays, new challenger
   ============================================================ */

const soundManager = new SoundManager();

let currentPair = null;   // {left: {id, url, label}, right: {id, url, label}}
let champion = null;      // the current reigning animal (winner stays)
let championSide = null;  // which side the champion is on ("left" or "right")
let timeLeft = 10;
let timerInterval = null;
let consecutiveTimeouts = 0;
const MAX_CONSECUTIVE_TIMEOUTS = 3;
let voting = false;
let isFirstRound = true;

// ---- DOM refs ----
const imgLeft = document.getElementById("img-left");
const imgRight = document.getElementById("img-right");
const labelLeft = document.getElementById("label-left");
const labelRight = document.getElementById("label-right");
const cardLeft = document.getElementById("card-left");
const cardRight = document.getElementById("card-right");
const cardsEl = document.getElementById("cards");
const loadingEl = document.getElementById("loading");
const errorEl = document.getElementById("error-message");
const timerBar = document.getElementById("timer-bar");
const timerNumber = document.getElementById("timer-number");
const leaderboardSection = document.getElementById("leaderboard-section");
const leaderboardEl = document.getElementById("leaderboard");
const streakInfo = document.getElementById("streak-info");
const championNameEl = document.getElementById("champion-name");
const winStreakEl = document.getElementById("win-streak");

// ---- Init ----
document.addEventListener("DOMContentLoaded", () => {
    loadPair();

    document.getElementById("mute-btn").addEventListener("click", () => {
        soundManager.toggleMute();
        document.getElementById("mute-btn").innerHTML = soundManager.muted ? "&#128263;" : "&#128264;";
    });
});

// ---- Load initial pair (first round only) ----
async function loadPair() {
    stopTimer();
    voting = false;
    isFirstRound = true;
    champion = null;
    championSide = null;

    loadingEl.classList.remove("hidden");
    cardsEl.classList.add("hidden");
    errorEl.classList.add("hidden");
    streakInfo.classList.add("hidden");

    try {
        const resp = await fetch("/api/pair");
        if (!resp.ok) throw new Error("API error");
        const data = await resp.json();

        if (data.error || !data.pair || data.pair.length < 2) {
            throw new Error(data.error || "Not enough animals");
        }

        currentPair = {
            left: data.pair[0],
            right: data.pair[1],
        };

        resetCardAnimations();
        displayPair();

        loadingEl.classList.add("hidden");
        cardsEl.classList.remove("hidden");

        soundManager.play("whoosh");
        startTimer();

    } catch (e) {
        loadingEl.classList.add("hidden");
        errorEl.classList.remove("hidden");
    }
}

// ---- Load a new challenger (bracket rounds after first) ----
async function loadChallenger() {
    stopTimer();
    voting = false;

    // Champion stays on its side, show loading on the other
    const challengerSide = championSide === "left" ? "right" : "left";
    const challengerImg = challengerSide === "left" ? imgLeft : imgRight;
    const challengerLabel = challengerSide === "left" ? labelLeft : labelRight;
    const challengerCard = challengerSide === "left" ? cardLeft : cardRight;

    // Fade out the challenger side briefly
    challengerCard.classList.add("challenger-loading");
    // Clear old image immediately so it doesn't show stale content while loading
    challengerImg.src = "";

    try {
        const resp = await fetch("/api/challenger");
        if (!resp.ok) throw new Error("API error");
        const data = await resp.json();

        if (data.error || !data.animal) {
            throw new Error(data.error || "No challenger");
        }

        const newAnimal = data.animal;

        // Update the pair
        if (challengerSide === "left") {
            currentPair.left = newAnimal;
        } else {
            currentPair.right = newAnimal;
        }

        // Preload the image before showing it
        const preload = new Image();
        preload.onload = function() {
            challengerCard.classList.remove("challenger-loading");
            challengerCard.style.animation = "none";
            void challengerCard.offsetHeight;
            challengerCard.style.animation = "slideUp 0.4s ease-out both";

            challengerImg.src = newAnimal.url;
            challengerLabel.textContent = newAnimal.label;

            soundManager.play("whoosh");
            startTimer();
        };
        preload.onerror = function() {
            // Image failed to load, show it anyway with fallback
            challengerCard.classList.remove("challenger-loading");
            challengerCard.style.animation = "none";
            void challengerCard.offsetHeight;
            challengerCard.style.animation = "slideUp 0.4s ease-out both";

            challengerImg.src = newAnimal.url;
            challengerLabel.textContent = newAnimal.label;

            soundManager.play("whoosh");
            startTimer();
        };
        preload.src = newAnimal.url;

    } catch (e) {
        challengerCard.classList.remove("challenger-loading");
        // If we can't get a challenger, just load a full pair
        loadPair();
    }
}

// ---- Display helpers ----
function displayPair() {
    imgLeft.src = currentPair.left.url;
    imgRight.src = currentPair.right.url;
    labelLeft.textContent = currentPair.left.label;
    labelRight.textContent = currentPair.right.label;
}

function resetCardAnimations() {
    cardLeft.classList.remove("winner-pop", "loser-shrink", "timeout-pick", "challenger-loading");
    cardRight.classList.remove("winner-pop", "loser-shrink", "timeout-pick", "challenger-loading");
    cardLeft.style.animation = "none";
    cardRight.style.animation = "none";
    void cardLeft.offsetHeight;
    void cardRight.offsetHeight;
    cardLeft.style.animation = "";
    cardRight.style.animation = "";
}

function updateStreakDisplay() {
    if (champion) {
        const wins = champion.votes || 0;
        streakInfo.classList.remove("hidden");
        championNameEl.textContent = champion.label;
        if (wins > 1) {
            winStreakEl.textContent = wins + " wins!";
        } else if (wins === 1) {
            winStreakEl.textContent = "1 win";
        } else {
            winStreakEl.textContent = "defending";
        }
    } else {
        streakInfo.classList.add("hidden");
    }
}

// ---- Vote ----
async function vote(side) {
    if (voting || !currentPair) return;
    voting = true;
    stopTimer();
    consecutiveTimeouts = 0;

    const winner = side === "left" ? currentPair.left : currentPair.right;
    const loser = side === "left" ? currentPair.right : currentPair.left;
    const winnerCard = side === "left" ? cardLeft : cardRight;
    const loserCard = side === "left" ? cardRight : cardLeft;

    winnerCard.classList.add("winner-pop");
    loserCard.classList.add("loser-shrink");
    soundManager.play("boop");
    launchConfetti();

    try {
        const resp = await fetch("/api/vote", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ winner_id: winner.id, loser_id: loser.id }),
        });
        const data = await resp.json();
        winner.votes = data.votes;
    } catch (e) {
        // vote failed silently
    }

    // Winner becomes/stays the champion
    champion = winner;
    championSide = side;
    isFirstRound = false;

    await updateLeaderboard();
    updateStreakDisplay();

    // Brief pause to see animation, then bring in new challenger
    setTimeout(() => {
        resetCardAnimations();
        loadChallenger();
    }, 700);
}

// ---- Timeout handler ----
function handleTimeout() {
    if (voting || !currentPair) return;
    voting = true;
    consecutiveTimeouts++;
    soundManager.play("buzzer");

    const side = Math.random() < 0.5 ? "left" : "right";
    const winnerCard = side === "left" ? cardLeft : cardRight;
    winnerCard.classList.add("timeout-pick");

    const winner = side === "left" ? currentPair.left : currentPair.right;
    const loser = side === "left" ? currentPair.right : currentPair.left;

    fetch("/api/vote", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ winner_id: winner.id, loser_id: loser.id }),
    }).then(r => r.json()).then(data => {
        winner.votes = data.votes;
    }).catch(() => {});

    champion = winner;
    championSide = side;
    isFirstRound = false;

    if (consecutiveTimeouts >= MAX_CONSECUTIVE_TIMEOUTS) {
        setTimeout(() => {
            window.location.href = "/results";
        }, 800);
        return;
    }

    updateLeaderboard();
    updateStreakDisplay();

    setTimeout(() => {
        resetCardAnimations();
        loadChallenger();
    }, 1000);
}

// ---- Timer ----
function startTimer() {
    timeLeft = 10;
    updateTimerDisplay();
    timerInterval = setInterval(() => {
        timeLeft--;
        updateTimerDisplay();
        if (timeLeft <= 0) {
            clearInterval(timerInterval);
            timerInterval = null;
            handleTimeout();
        }
    }, 1000);
}

function stopTimer() {
    if (timerInterval) {
        clearInterval(timerInterval);
        timerInterval = null;
    }
}

function updateTimerDisplay() {
    const pct = (timeLeft / 10) * 100;
    timerBar.style.width = pct + "%";

    timerBar.classList.remove("warning", "danger");
    timerNumber.classList.remove("warning", "danger");

    if (timeLeft <= 3 && timeLeft > 0) {
        timerBar.classList.add("danger");
        timerNumber.classList.add("danger");
    } else if (timeLeft <= 5) {
        timerBar.classList.add("warning");
        timerNumber.classList.add("warning");
    }

    timerNumber.textContent = timeLeft;
}

// ---- Leaderboard ----
async function updateLeaderboard() {
    try {
        const resp = await fetch("/api/leaderboard");
        const data = await resp.json();
        const top10 = data.leaderboard.slice(0, 10);

        if (top10.length === 0) {
            leaderboardSection.classList.add("hidden");
            return;
        }

        leaderboardSection.classList.remove("hidden");
        const medals = ["\uD83E\uDD47", "\uD83E\uDD48", "\uD83E\uDD49"];

        leaderboardEl.innerHTML = top10.map((a, i) => {
            const medal = i < 3 ? `<span class="lb-medal">${medals[i]}</span>` : "";
            return `<div class="lb-item"><img class="lb-thumb" src="${a.url}" alt="${a.label}" onerror="this.src='/static/images/placeholder.png'">${medal}${a.label} (${a.votes})</div>`;
        }).join("");

    } catch (e) {
        // silently fail
    }
}

// ---- Finish ----
function finishGame() {
    stopTimer();
    window.location.href = "/results";
}
