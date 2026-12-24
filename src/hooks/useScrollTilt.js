import { useEffect } from "react";

const NEAR = 0.3; // share of the way from the middle of the screen to its edge
const LEAVE = 0.4; // a little further, so a card on the border does not flicker
const PEEK_MS = 1300;

const cards = new Set(); // only the ones on screen
let frame = 0;

/*
 * Without a mouse, scrolling plays its part: a card leans back as it enters, rises and catches the
 * light in the middle of the screen, and leans the other way as it leaves. It writes the same
 * variables as the pointer does in TiltCard.jsx, so both share the styles in index.css.
 */
const update = () => {
  frame = 0;
  const middle = window.innerHeight / 2;
  const width = window.innerWidth;
  // Read every box first, then write: mixing the two would force a layout per card
  const boxes = [...cards].map((card) => [card, card.getBoundingClientRect()]);
  boxes.forEach(([card, box]) => {
    const offset = (box.top + box.height / 2 - middle) / (middle + box.height / 2);
    const y = Math.min(1, Math.max(-1, offset));
    const away = Math.abs(y);
    const column = (box.left + box.width / 2) / width - 0.5;
    const side = Math.abs(column) > 0.1 ? Math.sign(column) : card.scrollTilt.side;
    card.style.setProperty("--px", (side * y * 0.6).toFixed(3));
    card.style.setProperty("--py", (-y).toFixed(3));
    card.style.setProperty("--lift", Math.max(0, 1 - away * 1.8).toFixed(3));

    if (away < NEAR && !("near" in card.dataset)) {
      card.dataset.near = "";
      if (!card.scrollTilt.met) {
        card.scrollTilt.met = true;
        card.dataset.peek = ""; // cards that turn over show it once
        setTimeout(() => delete card.dataset.peek, PEEK_MS);
      }
    } else if (away > LEAVE) {
      delete card.dataset.near;
    }
  });
};

const schedule = () => {
  frame ||= requestAnimationFrame(update);
};

const show = (card) => {
  if (!cards.size) {
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
  }
  cards.add(card);
  schedule();
};

const hide = (card) => {
  cards.delete(card);
  delete card.dataset.near;
  if (!cards.size) {
    window.removeEventListener("scroll", schedule);
    window.removeEventListener("resize", schedule);
  }
};

export const useScrollTilt = (ref) => {
  useEffect(() => {
    const card = ref.current;
    const wanted =
      window.matchMedia("(hover: none)").matches &&
      !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (!wanted) return undefined;

    // Cards in a single column lean to alternating sides
    const place = [...card.parentElement.children].indexOf(card);
    card.scrollTilt = { side: place % 2 ? 1 : -1, met: false };
    card.dataset.scroll = "";
    const observer = new IntersectionObserver((entries) =>
      (entries.at(-1).isIntersecting ? show : hide)(card)
    );
    observer.observe(card);
    return () => {
      observer.disconnect();
      hide(card);
      delete card.dataset.scroll;
    };
  }, [ref]);
};
