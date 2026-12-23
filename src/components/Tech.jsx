/* eslint-disable react/prop-types -- project has no prop-types */
import { styles } from "../styles";
import {
  alsoUsed,
  featuredProjects,
  moreProjects,
  technologies,
} from "../constants";
import TiltCard from "./TiltCard";

const sideProjects = moreProjects.flatMap(({ items }) =>
  items.map(({ stack, image }) => ({ stack: stack.split(", "), image }))
);

// Where a tool was used, as text ("Physio, Nixara, 4 side projects") and as up to three pictures
const usage = ({ name, at = [] }) => {
  const uses = ({ stack }) => stack.includes(name);
  const featured = featuredProjects.filter(uses);
  const side = sideProjects.filter(uses);
  const sideLabel = side.length
    ? [`${side.length} side project${side.length > 1 ? "s" : ""}`]
    : [];
  return {
    text: [...featured.map((project) => project.name), ...at, ...sideLabel].join(", "),
    pictures: [
      ...featured.flatMap(({ image, screens }) => image ?? screens?.[0].image ?? []),
      ...side.map(({ image }) => image),
    ].slice(0, 3),
  };
};

const COLOURS = {
  marigold: "bg-accent",
  light: "bg-accent-light",
  charcoal: "bg-primary text-white-100",
  slate: "bg-tertiary text-white-100",
  stone: "bg-secondary",
};

// The pictures lie like loose photos at the bottom edge; picking the card up lifts and spreads them
const FAN = {
  1: ["translate-y-5 -rotate-3 group-hover:translate-y-0 group-hover:rotate-0"],
  2: [
    "translate-y-6 -rotate-3 group-hover:translate-y-1 group-hover:-translate-x-2 group-hover:-rotate-[8deg]",
    "translate-y-4 rotate-3 group-hover:-translate-y-1 group-hover:translate-x-2 group-hover:rotate-6",
  ],
  3: [
    "translate-y-6 -rotate-6 group-hover:translate-y-2 group-hover:-translate-x-3 group-hover:-rotate-12",
    "z-10 translate-y-3 group-hover:-translate-y-2",
    "translate-y-6 rotate-6 group-hover:translate-y-2 group-hover:translate-x-3 group-hover:rotate-12",
  ],
};

const ToolCard = ({ item, group, colour }) => {
  const { text, pictures } = usage(item);

  return (
    <TiltCard
      as="li"
      max={9}
      className="group"
      bodyClassName={`flex min-h-[15rem] flex-col overflow-hidden rounded-3xl p-5 sm:min-h-[20rem] sm:p-6 ${COLOURS[colour]}`}
    >
      <p className="text-sm font-semibold">{group}</p>
      <h3
        className={`font-extrabold leading-[0.95] [font-stretch:75%] ${
          pictures.length
            ? "mt-2 text-[clamp(1.75rem,3.2vw,2.75rem)]"
            : "mt-auto text-[clamp(2.25rem,5vw,4.5rem)]"
        }`}
      >
        {item.name}
      </h3>
      <p className="mt-2.5 text-sm font-medium leading-snug sm:text-base sm:leading-snug">
        {text}
      </p>
      {pictures.length > 0 && (
        <div aria-hidden="true" className="tilt-float mt-auto flex h-[4.5rem] justify-center pt-3 [--depth:8px] sm:h-32">
          {pictures.map((picture, index) => (
            <img
              key={picture}
              src={picture}
              alt=""
              loading="lazy"
              className={`h-20 w-24 shrink-0 rounded-xl border-[3px] border-white-100 object-cover object-left-top shadow-card transition-transform duration-500 ease-out motion-reduce:transform-none motion-reduce:transition-none sm:h-32 sm:w-44 ${
                pictures.length > 1 ? "-mx-6 sm:-mx-11" : ""
              } ${FAN[pictures.length][index]}`}
            />
          ))}
        </div>
      )}
    </TiltCard>
  );
};

const Tech = () => (
  <section aria-labelledby="tech-title" className="bg-white-100 text-primary">
    <div className={`${styles.paddingX} mx-auto max-w-[90rem] py-20 lg:py-28`}>
      <h2
        id="tech-title"
        className="text-section font-extrabold [font-stretch:75%]"
      >
        What I build with
      </h2>

      <ul className="mt-10 grid grid-cols-2 gap-3 sm:gap-5 md:grid-cols-3 lg:mt-14 lg:grid-cols-4">
        {technologies.flatMap(({ title, colour, items }) =>
          items.map((item) => (
            <ToolCard key={item.name} item={item} group={title} colour={colour} />
          ))
        )}
        <TiltCard
          as="li"
          max={9}
          className="md:col-span-3"
          bodyClassName="flex min-h-[15rem] flex-col rounded-3xl border-2 border-primary p-5 sm:min-h-[20rem] sm:p-6"
        >
          <h3 className="text-sm font-semibold">Also</h3>
          <p className="mt-2 text-xl font-bold leading-snug sm:text-2xl sm:leading-snug">
            {alsoUsed.join(", ")}
          </p>
        </TiltCard>
      </ul>
    </div>
  </section>
);

export default Tech;
