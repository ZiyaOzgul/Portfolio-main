/* eslint-disable react/prop-types -- project has no prop-types */

// A plus that turns into a cross
const RevealButton = ({ open, label, className = "", ...rest }) => (
  <button
    type="button"
    aria-expanded={open}
    aria-label={label}
    {...rest}
    className={`grid h-11 w-11 place-items-center rounded-full ${className}`}
  >
    <svg
      viewBox="0 0 20 20"
      aria-hidden="true"
      className={`h-5 w-5 transition-transform duration-500 ease-out motion-reduce:transition-none ${
        open ? "rotate-45" : ""
      }`}
    >
      <path d="M10 3v14M3 10h14" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" />
    </svg>
  </button>
);

export default RevealButton;
