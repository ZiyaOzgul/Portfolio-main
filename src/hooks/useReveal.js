import { useEffect, useRef, useState } from "react";

const HOVER_DELAY = 140; // so cards do not open while the pointer only passes over them

// Extra content that opens on mouse hover, and by button for touch and keyboard.
export const useReveal = () => {
  const [open, setOpen] = useState(false);
  const timer = useRef();

  useEffect(() => () => clearTimeout(timer.current), []);

  const show = (value) => {
    clearTimeout(timer.current);
    setOpen(value);
  };

  return {
    open,
    toggle: () => show(!open),
    hoverProps: {
      onPointerEnter: ({ pointerType }) => {
        if (pointerType !== "mouse") return;
        clearTimeout(timer.current);
        timer.current = setTimeout(() => setOpen(true), HOVER_DELAY);
      },
      onPointerLeave: ({ pointerType }) => {
        if (pointerType === "mouse") show(false);
      },
      onKeyDown: ({ key }) => {
        if (key === "Escape") show(false);
      },
    },
  };
};
