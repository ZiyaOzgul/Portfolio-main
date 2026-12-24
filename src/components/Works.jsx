/* eslint-disable react/prop-types -- project has no prop-types */
import { useReveal } from "../hooks/useReveal";
import { styles } from "../styles";
import { featuredProjects, moreProjects } from "../constants";
import BenchmarkChart from "./BenchmarkChart";
import RevealButton from "./RevealButton";
import TiltCard from "./TiltCard";

const external = { target: "_blank", rel: "noopener noreferrer" };

const DARK = { panel: "bg-tertiary text-white-100", button: "bg-accent text-primary", sheet: "bg-accent text-primary" };
const CREAM = { panel: "bg-white-100 text-primary", button: "bg-primary text-white-100", sheet: "bg-primary text-white-100" };

const WIDE = { panel: "bg-accent text-primary", button: "bg-primary text-white-100", sheet: "bg-primary text-white-100", wide: true };

// One look per featured project, in order. WIDE ones span the full width.
const PANELS = [
  WIDE,
  CREAM,
  DARK,
  WIDE,
  DARK,
  CREAM,
];

// Three phones; on narrow screens the outer two run off the edges so the middle one stays readable.
// When the card opens they spread like a hand of cards.
const PHONE_REST = ["mt-14", "z-10", "mt-14"];
const PHONE_OPEN = [
  "-rotate-6 -translate-x-1 -translate-y-6",
  "-translate-y-6 lg:-translate-y-8",
  "rotate-6 translate-x-1 -translate-y-6",
];

// The same spread on touch screens, when the card is in the middle of the screen
const PHONE_NEAR = [
  "near:-rotate-6 near:-translate-x-1 near:-translate-y-6",
  "near:-translate-y-6",
  "near:rotate-6 near:translate-x-1 near:-translate-y-6",
];

const PhoneScreens = ({ screens, open }) => (
  <div className="flex items-start justify-center gap-3 pt-8 max-lg:overflow-hidden max-lg:aspect-[8/9] sm:gap-5 sm:px-9 sm:max-lg:aspect-[7/4] lg:h-[34rem] lg:pl-0 lg:pt-10">
    {screens.map(({ image, alt }, index) => (
      <div
        key={image}
        className={`tilt-float w-[56%] shrink-0 sm:w-auto sm:min-w-0 sm:flex-1 sm:shrink ${PHONE_REST[index]}`}
        style={{ "--depth": index === 1 ? "14px" : "7px" }}
      >
        <img
          src={image}
          alt={alt}
          loading="lazy"
          width="560"
          height="1212"
          className={`h-auto w-full rounded-t-[1.75rem] border-[6px] border-b-0 border-primary shadow-card transition-transform duration-700 ease-out motion-reduce:transition-none lg:rounded-[1.75rem] lg:border-b-[6px] ${
            open ? PHONE_OPEN[index] : PHONE_NEAR[index]
          }`}
        />
      </div>
    ))}
  </div>
);

const PageScreen = ({ image, alt, open }) => (
  <div className="tilt-float pl-6 sm:pl-9" style={{ "--depth": "10px" }}>
    <img
      src={image}
      alt={alt}
      loading="lazy"
      width="1400"
      height="820"
      className={`aspect-[16/10] w-full origin-bottom-right rounded-tl-2xl object-cover object-left-top shadow-card transition-transform duration-700 ease-out motion-reduce:transition-none ${
        open ? "lg:scale-[1.04]" : "near:scale-[1.04]"
      }`}
    />
  </div>
);

const FeaturedProject = ({ project, panel, button, sheet, wide }) => {
  const { name, kind, description, details, stack, image, alt, screens, chart, credit, links = [] } = project;
  const { open, toggle, hoverProps } = useReveal();

  return (
    <TiltCard
      as="li"
      max={wide ? 2 : 3.5}
      className={wide ? "lg:col-span-2" : ""}
      bodyClassName={`flex flex-col overflow-hidden rounded-3xl ${panel} ${
        wide ? "lg:grid lg:grid-cols-[5fr_7fr]" : ""
      }`}
      {...hoverProps}
    >
      <div className="flex flex-1 flex-col items-start p-6 sm:p-9">
        <p className="pr-14 font-semibold">{kind}</p>
        <h3 className="mt-1 text-project font-extrabold [font-stretch:75%]">
          {name}
        </h3>
        <p className="mt-4 max-w-[46ch] text-lg leading-snug">{description}</p>
        <p className="mt-4 text-sm font-medium">{stack.join(", ")}</p>
        {links.length > 0 && (
          <div className="mt-6 flex flex-wrap gap-3">
            {links.map(({ label, href }) => (
              <a
                key={href}
                href={href}
                {...external}
                aria-label={`${label}: ${name}`}
                className={`inline-flex min-h-12 items-center rounded-full px-5 font-semibold transition-transform duration-200 ease-out hover:-translate-y-0.5 active:translate-y-0 ${button}`}
              >
                {label}
              </a>
            ))}
          </div>
        )}
        {credit && <p className="mt-6 max-w-[46ch] text-xs lg:mt-auto">{credit}</p>}
      </div>

      <div className="relative flex flex-col justify-end">
        {/* Below lg it unfolds above the picture; from lg it slides up over it */}
        <div className="sheet" data-open={open}>
          <div className="min-h-0 overflow-hidden">
            <ul className={`mx-6 mb-6 space-y-2.5 rounded-2xl p-5 leading-snug sm:mx-9 lg:mx-5 lg:mb-5 lg:p-6 ${sheet}`}>
              {details.map((detail) => (
                <li key={detail} className="flex gap-3">
                  <span aria-hidden="true" className="mt-[0.45em] h-2 w-2 shrink-0 rounded-full bg-current" />
                  {detail}
                </li>
              ))}
            </ul>
          </div>
        </div>
        {screens && <PhoneScreens screens={screens} open={open} />}
        {image && <PageScreen image={image} alt={alt} open={open} />}
        {chart && <BenchmarkChart chart={chart} open={open} />}
      </div>

      <RevealButton
        open={open}
        onClick={toggle}
        label={`More about ${name}`}
        className={`absolute right-5 top-5 sm:right-7 sm:top-7 ${button}`}
      />
    </TiltCard>
  );
};

// The whole card is the link. When it is picked up, phone captures scroll and web pages come closer.
const SideProject = ({ name, stack, image, href, phone }) => (
  <TiltCard as="li" max={7} bodyClassName="rounded-3xl">
    <a
      href={href}
      {...external}
      className="group flex h-full flex-col overflow-hidden rounded-3xl bg-tertiary transition-colors duration-300 lit:bg-accent lit:text-primary focus-visible:bg-accent focus-visible:text-primary"
    >
      <span className={`block overflow-hidden ${phone ? "px-8 pt-8" : ""}`}>
        <img
          src={image}
          alt=""
          loading="lazy"
          width={phone ? 360 : 880}
          height={phone ? 720 : 550}
          className={
            phone
              ? "aspect-[4/5] w-full rounded-t-2xl object-cover object-top shadow-card motion-safe:transition-[object-position] motion-safe:duration-[1600ms] motion-safe:ease-in-out motion-safe:lit:object-bottom"
              : "aspect-[16/10] w-full object-cover object-left-top motion-safe:transition-transform motion-safe:duration-700 motion-safe:ease-out motion-safe:lit:scale-[1.07]"
          }
        />
      </span>
      <span className="flex flex-1 items-end justify-between gap-4 p-6">
        <span className="min-w-0">
          <span className="block text-3xl font-extrabold leading-none [font-stretch:75%]">
            {name}
          </span>
          <span className="mt-2 block leading-snug text-secondary lit:text-primary group-focus-visible:text-primary">
            {stack}
          </span>
        </span>
        <span className="shrink-0 font-bold underline decoration-2 underline-offset-4">
          Code
        </span>
      </span>
    </a>
  </TiltCard>
);

const Works = () => (
  <section
    id="work"
    className={`${styles.paddingX} mx-auto max-w-[90rem] scroll-mt-6 py-20 text-white-100 lg:py-28`}
  >
    <h2 className="text-section font-extrabold [font-stretch:75%]">
      Selected work
    </h2>

    <ul className="mt-10 grid gap-5 lg:mt-14 lg:grid-cols-2">
      {featuredProjects.map((project, index) => (
        <FeaturedProject
          key={project.name}
          project={project}
          {...PANELS[index % PANELS.length]}
        />
      ))}
    </ul>

    <h2 className="mt-20 text-statement font-extrabold [font-stretch:75%] lg:mt-28">
      Practice and side projects
    </h2>
    {moreProjects.map(({ title, phone, items }) => (
      <div key={title} className="mt-10">
        <h3 className="text-2xl font-bold text-accent">{title}</h3>
        <ul
          className={`mt-5 grid gap-5 sm:grid-cols-2 ${
            phone ? "xl:grid-cols-4" : "lg:grid-cols-3"
          }`}
        >
          {items.map((item) => (
            <SideProject key={item.href} phone={phone} {...item} />
          ))}
        </ul>
      </div>
    ))}
  </section>
);

export default Works;
