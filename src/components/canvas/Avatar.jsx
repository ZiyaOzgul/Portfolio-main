/* eslint-disable react/prop-types -- project has no prop-types */
import { Suspense, lazy, useEffect, useRef, useState } from "react";
import { useReducedMotion } from "framer-motion";
import CanvasErrorBoundary from "./CanvasErrorBoundary";

// Three.js loads after the page: until then, and wherever it cannot run, the poster stands in
const AvatarScene = lazy(() => import("./AvatarScene"));

const POSTER_URL = "/avatar/ziya.webp"; // taken from the live scene by art/avatar/poster.mjs
const TOUCH_MEMORY = 2500; // how long the character keeps looking at where a finger was, in ms

const clamp = (value) => Math.min(1, Math.max(-1, value));

const Poster = ({ hidden }) => (
  <img
    src={POSTER_URL}
    alt="3D character of Ziya with round glasses, a beard and short tousled dark hair"
    className={`absolute inset-0 w-full h-full object-contain object-bottom transition-opacity duration-500 ${
      hidden ? "opacity-0" : "opacity-100"
    }`}
  />
);

const AvatarCanvas = () => {
  const wrapper = useRef(null);
  // Where the visitor is (-1..1), until when that counts, and how far the page is scrolled
  const gaze = useRef({ x: 0, y: 0, until: 0, scroll: 0 });
  const [visible, setVisible] = useState(true);
  const [ready, setReady] = useState(false);
  const reducedMotion = useReducedMotion();
  const live = !reducedMotion && !navigator.connection?.saveData;

  useEffect(() => {
    if (!live) {
      setReady(false);
      return undefined;
    }

    // Track the whole window: the character should notice the visitor anywhere on the page.
    const onPointer = ({ clientX, clientY, pointerType }) => {
      const box = wrapper.current.getBoundingClientRect();
      const dx = clientX - (box.left + box.width / 2);
      const dy = clientY - (box.top + box.height * 0.35);
      gaze.current.x = clamp(dx / (window.innerWidth / 2));
      gaze.current.y = clamp(dy / (window.innerHeight / 2));
      gaze.current.until =
        pointerType === "mouse" ? Infinity : performance.now() + TOUCH_MEMORY;
    };
    const onScroll = () => {
      gaze.current.scroll = Math.min(1, window.scrollY / window.innerHeight);
    };
    const observer = new IntersectionObserver((entries) =>
      setVisible(entries.at(-1).isIntersecting),
    );
    observer.observe(wrapper.current);
    onScroll();
    const passive = { passive: true };
    window.addEventListener("pointerdown", onPointer, passive);
    window.addEventListener("pointermove", onPointer, passive);
    window.addEventListener("scroll", onScroll, passive);
    return () => {
      observer.disconnect();
      window.removeEventListener("pointerdown", onPointer);
      window.removeEventListener("pointermove", onPointer);
      window.removeEventListener("scroll", onScroll);
    };
  }, [live]);

  return (
    <div ref={wrapper} className="relative w-full h-full">
      <Poster hidden={live && ready} />
      {live && (
        <CanvasErrorBoundary>
          <Suspense fallback={null}>
            <AvatarScene gaze={gaze} visible={visible} onReady={setReady} />
          </Suspense>
        </CanvasErrorBoundary>
      )}
    </div>
  );
};

export default AvatarCanvas;
