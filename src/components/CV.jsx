/* eslint-disable react/prop-types -- project has no prop-types */
import { useEffect } from "react";
import { Link } from "react-router-dom";

import { styles } from "../styles";
import {
  contact,
  education,
  experiences,
  featuredProjects,
  skills,
} from "../constants";

const button =
  "inline-flex min-h-12 items-center rounded-full border-2 border-primary px-5 font-semibold transition-transform duration-200 ease-out hover:-translate-y-0.5 active:translate-y-0";
const textLink =
  "font-bold underline decoration-2 underline-offset-4 hover:decoration-4 print:decoration-1";

const contactLinks = [
  { label: contact.email, href: `mailto:${contact.email}` },
  { label: contact.phone, href: `tel:${contact.phone.replace(/\s/g, "")}` },
  // Full addresses, so they can still be read on paper
  ...contact.profiles.map(({ href }) => ({
    label: href.replace(/^https:\/\/(www\.)?/, ""),
    href,
  })),
];

const external = (href) =>
  href.startsWith("http")
    ? { target: "_blank", rel: "noopener noreferrer" }
    : {};

const Block = ({ title, children }) => (
  <section className="grid gap-x-10 gap-y-6 border-t-2 border-primary py-10 lg:grid-cols-[13rem_1fr] print:grid-cols-[8.5rem_1fr] print:gap-x-6 print:border-t print:py-4">
    <h2 className="text-4xl font-extrabold leading-none [font-stretch:75%] print:break-after-avoid print:text-2xl">
      {title}
    </h2>
    <div>{children}</div>
  </section>
);

const CV = () => {
  useEffect(() => {
    const previous = document.title;
    document.title = "Ziya Özgül CV"; // also the suggested PDF file name
    return () => {
      document.title = previous;
    };
  }, []);

  return (
    <div className="min-h-screen bg-white-100 text-primary [color-scheme:light] print:min-h-0 print:bg-white">
      <header className="bg-accent print:bg-white">
        <div
          className={`${styles.paddingX} mx-auto max-w-[75rem] pb-12 pt-6 print:p-0 print:pb-5`}
        >
          <div className="flex flex-wrap justify-between gap-3 print:hidden">
            <Link to="/" className={button}>
              Back to portfolio
            </Link>
            <button
              type="button"
              onClick={() => window.print()}
              className={`${button} bg-primary text-white-100`}
            >
              Save as PDF
            </button>
          </div>

          <h1 className="mt-14 text-section font-extrabold [font-stretch:75%] print:mt-0 print:text-6xl">
            Ziya Özgül
          </h1>
          <p className="mt-4 text-2xl font-bold print:mt-1 print:text-xl">
            AI engineer, mobile and web
          </p>
          <ul className="mt-6 flex flex-wrap gap-x-7 gap-y-1 print:mt-2 print:gap-x-5">
            {contactLinks.map(({ label, href }) => (
              <li key={href}>
                <a
                  href={href}
                  {...external(href)}
                  className={`inline-flex min-h-11 items-center break-all print:min-h-0 ${textLink}`}
                >
                  {label}
                </a>
              </li>
            ))}
          </ul>
        </div>
      </header>

      <main
        className={`${styles.paddingX} mx-auto max-w-[75rem] pb-16 print:p-0`}
      >
        <p className="max-w-[62ch] py-10 text-xl font-medium leading-snug print:max-w-none print:py-0 print:pb-4 print:text-base">
          AI engineer and mobile developer with 3+ years of experience building
          cross-platform apps with React Native and TypeScript. Builds AI-native products, from
          retrieval over legal sources to apps on Claude and OpenAI models.
          Shipped a production app on Google Play with full-cycle ownership.
          Actively seeking remote opportunities with international teams.
        </p>

        <Block title="Experience">
          <ol className="space-y-10 print:space-y-4">
            {experiences.map(
              ({ role, company, note, date, bullets, tags, link }) => (
                <li
                  key={`${company}-${date}`}
                  className="print:break-inside-avoid"
                >
                  <div className="flex flex-wrap items-baseline justify-between gap-x-6">
                    <h3 className="text-2xl font-bold leading-tight print:text-lg">
                      {role}
                    </h3>
                    <p className="font-bold">{date}</p>
                  </div>
                  <p className="text-lg font-medium print:text-base">
                    {company}
                    {note && ` (${note})`}
                    {link && (
                      <>
                        {", "}
                        <a href={link} {...external(link)} className={textLink}>
                          live on Google Play
                        </a>
                      </>
                    )}
                  </p>
                  <ul className="mt-3 max-w-[70ch] list-disc space-y-1.5 pl-5 leading-snug print:mt-1 print:max-w-none print:space-y-0.5">
                    {bullets.map((bullet) => (
                      <li key={bullet}>{bullet}</li>
                    ))}
                  </ul>
                  <p className="mt-3 text-sm font-semibold print:mt-1">
                    {tags.join(", ")}
                  </p>
                </li>
              )
            )}
          </ol>
        </Block>

        <Block title="Projects">
          <ul className="space-y-6 print:space-y-2.5">
            {featuredProjects
              .filter(({ name }) => !experiences.some(({ company }) => company === name))
              .map(({ name, kind, description, stack }) => (
                <li key={name} className="print:break-inside-avoid">
                  <h3 className="text-xl font-bold leading-tight print:text-base">
                    {name}
                    <span className="font-medium">, {kind.replace(/^[A-Z](?=[a-z])/, (letter) => letter.toLowerCase())}</span>
                  </h3>
                  <p className="mt-1 max-w-[70ch] leading-snug print:mt-0 print:max-w-none">
                    {description}
                  </p>
                  <p className="mt-1.5 text-sm font-semibold print:mt-0.5">
                    {stack.join(", ")}
                  </p>
                </li>
              ))}
          </ul>
        </Block>

        <Block title="Skills">
          <dl className="space-y-3 print:space-y-1">
            {skills.map(({ title, items }) => (
              <div
                key={title}
                className="grid gap-x-6 sm:grid-cols-[8rem_1fr] print:grid-cols-[7rem_1fr]"
              >
                <dt className="font-bold">{title}</dt>
                <dd>{items.join(", ")}</dd>
              </div>
            ))}
          </dl>
        </Block>

        <Block title="Education">
          <ul className="space-y-4 print:space-y-1.5">
            {education.map(({ title, place, date }) => (
              <li
                key={title}
                className="flex flex-wrap items-baseline justify-between gap-x-6"
              >
                <div>
                  <h3 className="text-xl font-bold leading-tight print:text-base">
                    {title}
                  </h3>
                  <p>{place}</p>
                </div>
                <p className="font-bold">{date}</p>
              </li>
            ))}
          </ul>
        </Block>
      </main>
    </div>
  );
};

export default CV;
