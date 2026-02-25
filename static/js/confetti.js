/* ============================================================
   confetti.js — Lightweight confetti burst on vote
   ============================================================ */

function launchConfetti() {
    const canvas = document.getElementById("confetti-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");

    canvas.width = window.innerWidth;
    canvas.height = window.innerHeight;

    const colors = ["#FF6B9D", "#00C9A7", "#FFD93D", "#C084FC", "#FF4D4D", "#6EC1E4"];
    const pieces = [];
    const PIECE_COUNT = 60;

    for (let i = 0; i < PIECE_COUNT; i++) {
        pieces.push({
            x: canvas.width * 0.5 + (Math.random() - 0.5) * 200,
            y: canvas.height * 0.4,
            vx: (Math.random() - 0.5) * 12,
            vy: -(Math.random() * 10 + 4),
            size: Math.random() * 8 + 4,
            color: colors[Math.floor(Math.random() * colors.length)],
            rotation: Math.random() * 360,
            rotSpeed: (Math.random() - 0.5) * 10,
            gravity: 0.25 + Math.random() * 0.15,
            opacity: 1,
        });
    }

    let frame = 0;
    const MAX_FRAMES = 90;

    function draw() {
        frame++;
        ctx.clearRect(0, 0, canvas.width, canvas.height);

        let alive = false;
        for (const p of pieces) {
            p.x += p.vx;
            p.vy += p.gravity;
            p.y += p.vy;
            p.rotation += p.rotSpeed;
            p.opacity = Math.max(0, 1 - frame / MAX_FRAMES);

            if (p.opacity <= 0) continue;
            alive = true;

            ctx.save();
            ctx.translate(p.x, p.y);
            ctx.rotate((p.rotation * Math.PI) / 180);
            ctx.globalAlpha = p.opacity;
            ctx.fillStyle = p.color;
            ctx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size * 0.6);
            ctx.restore();
        }

        if (alive && frame < MAX_FRAMES) {
            requestAnimationFrame(draw);
        } else {
            ctx.clearRect(0, 0, canvas.width, canvas.height);
        }
    }

    requestAnimationFrame(draw);
}
