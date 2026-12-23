/* eslint-disable react/prop-types -- project has no prop-types */

const canTilt = (event) =>
  event.pointerType === "mouse" &&
  !window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/*
 * A card that behaves like a physical one: it leans towards the pointer, lifts, throws its
 * shadow the other way and catches the light where the pointer is. The styles are `.tilt` in
 * index.css. The outer element stays still, so the pointer never slips off a moving edge.
 * `max` is the steepest angle in degrees: small for big cards.
 */
const TiltCard = ({ as: Tag = "div", max = 6, className = "", bodyClassName = "", children, ...rest }) => {
  const handleMove = (event) => {
    if (!canTilt(event)) return;
    const { style } = event.currentTarget;
    const box = event.currentTarget.getBoundingClientRect();
    const x = (event.clientX - box.left) / box.width;
    const y = (event.clientY - box.top) / box.height;
    style.setProperty("--px", (x * 2 - 1).toFixed(3));
    style.setProperty("--py", (y * 2 - 1).toFixed(3));
    style.setProperty("--lift", 1);
  };

  const handleLeave = ({ currentTarget }) => {
    ["--px", "--py", "--lift"].forEach((name) =>
      currentTarget.style.removeProperty(name)
    );
  };

  return (
    <Tag
      {...rest}
      className={`tilt ${className}`}
      style={{ "--max": `${max}deg` }}
      onPointerMove={handleMove}
      onPointerLeave={(event) => {
        handleLeave(event);
        rest.onPointerLeave?.(event);
      }}
    >
      <div className={`tilt-body ${bodyClassName}`}>
        {children}
        <span aria-hidden="true" className="tilt-light" />
      </div>
    </Tag>
  );
};

export default TiltCard;
