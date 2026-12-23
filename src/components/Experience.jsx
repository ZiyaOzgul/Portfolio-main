/* eslint-disable react/prop-types -- project has no prop-types */
import { Link } from "react-router-dom";

import { useReveal } from "../hooks/useReveal";
import { styles } from "../styles";
import { education, experiences } from "../constants";
import RevealButton from "./RevealButton";
import TiltCard from "./TiltCard";

// Own products alternate between the two bright papers; jobs are charcoal.
const paper = ({ note }, index) => {
  if (!note) return "bg-tertiary text-white-100";
  return index % 2 ? "bg-white-100 text-primary" : "bg-accent text-primary";
};

const face =
  "flip-face flex flex-col rounded-3xl p-6 sm:p-7 [grid-area:1/1]";

// Turns over: the front says what it is, the back what was done.
const ExperienceCard = ({ item, colours }) => {
  const { role, company, note, date, summary, bullets, tags, link } = item;
  const { open, toggle, hoverProps } = useReveal();

  return (
    <TiltCard
      as="li"
      max={5}
      className="md:max-lg:first:col-span-2"
      bodyClassName="rounded-3xl"
      {...hoverProps}
      onClick={(event) => {
        if (!event.target.closest("a")) toggle();
      }}
    >
      {/* No handler of its own: its click bubbles up to the card. First, so Tab goes on to the link. */}
      <RevealButton
        open={open}
        label={`What I did: ${company}`}
        className={`absolute z-10 bottom-5 right-5 ${
          note ? "bg-primary text-white-100" : "bg-accent text-primary"
        }`}
      />
      <div className="flip h-full min-h-[24rem]" data-open={open}>
        <div className={`${face} ${colours}`} aria-hidden={open}>
          <p className="font-bold">{date}</p>
          <div className="mt-auto pt-10">
            <h3 className="text-project font-extrabold [font-stretch:75%]">
              {company}
            </h3>
            {note && <p className="mt-2 first-letter:uppercase">{note}</p>}
            <p className="mt-4 text-lg font-bold leading-tight">{role}</p>
            <p className="mt-1.5 max-w-[42ch] pr-12 leading-snug">{summary}</p>
          </div>
        </div>
        <div className={`${face} flip-back ${colours}`} aria-hidden={!open}>
          <p className="text-xl font-extrabold">{company}</p>
          <ul className="mt-3 list-disc space-y-2 pl-5 leading-snug">
            {bullets.map((bullet) => (
              <li key={bullet}>{bullet}</li>
            ))}
          </ul>
          <p className="mt-auto pr-12 pt-5 text-sm font-semibold">
            {tags.join(", ")}
          </p>
          {link && (
            <a
              href={link}
              target="_blank"
              rel="noopener noreferrer"
              tabIndex={open ? 0 : -1}
              className="mt-2 inline-flex min-h-11 items-center self-start font-bold underline decoration-2 underline-offset-4"
            >
              Get it on Google Play
            </a>
          )}
        </div>
      </div>
    </TiltCard>
  );
};

const Experience = () => (
  <section
    aria-labelledby="experience-title"
    className={`${styles.paddingX} mx-auto max-w-[90rem] py-20 text-white-100 lg:py-28`}
  >
    <h2
      id="experience-title"
      className="text-section font-extrabold [font-stretch:75%]"
    >
      Experience
    </h2>

    <ol className="mt-10 grid gap-5 md:grid-cols-2 lg:mt-14 lg:grid-cols-3">
      {experiences.map((item, index) => (
        <ExperienceCard
          key={`${item.company}-${item.date}`}
          item={item}
          colours={paper(item, index)}
        />
      ))}
    </ol>

    <div className="mt-14 grid gap-x-8 gap-y-4 lg:grid-cols-3">
      {education.map(({ title, place, date }) => (
        <div key={title}>
          <h3 className="text-xl font-bold">{title}</h3>
          <p className="text-secondary">
            {place}, {date}
          </p>
        </div>
      ))}
      <Link
        to="/cv"
        className="mt-2 inline-flex min-h-12 items-center justify-self-start rounded-full bg-accent px-6 font-semibold text-primary transition-transform duration-200 ease-out hover:-translate-y-0.5 active:translate-y-0 lg:mt-0 lg:justify-self-end"
      >
        Read the full CV
      </Link>
    </div>
  </section>
);

export default Experience;
