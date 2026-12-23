import { useState } from "react";
import emailjs from "@emailjs/browser";

import { styles } from "../styles";
import { contact } from "../constants";

const {
  VITE_APP_EMAILJS_SERVICE_ID: SERVICE_ID,
  VITE_APP_EMAILJS_TEMPLATE_ID: TEMPLATE_ID,
  VITE_APP_EMAILJS_PUBLIC_KEY: PUBLIC_KEY,
} = import.meta.env;

const EMPTY = { name: "", email: "", message: "" };

const field =
  "mt-2 block w-full rounded-2xl border-2 border-primary bg-white-100 px-4 py-3 text-lg font-medium text-primary";
const textLink =
  "font-bold underline decoration-2 underline-offset-4 hover:decoration-4";

const send = ({ name, email, message }) => {
  if (!SERVICE_ID || !TEMPLATE_ID || !PUBLIC_KEY) {
    return Promise.reject(new Error("EmailJS keys are missing from .env"));
  }
  return emailjs.send(
    SERVICE_ID,
    TEMPLATE_ID,
    {
      from_name: name,
      to_name: "Ziya Özgül",
      from_email: email,
      to_email: contact.email,
      message,
    },
    PUBLIC_KEY
  );
};

const Contact = () => {
  const [form, setForm] = useState(EMPTY);
  const [status, setStatus] = useState("idle"); // idle | sending | sent | failed

  const handleChange = ({ target }) =>
    setForm((current) => ({ ...current, [target.name]: target.value }));

  const handleSubmit = async (event) => {
    event.preventDefault();
    if (status === "sending") return;
    setStatus("sending");
    try {
      await send(form);
      setForm(EMPTY);
      setStatus("sent");
    } catch (error) {
      console.error(error);
      setStatus("failed");
    }
  };

  const mailto = `mailto:${contact.email}?body=${encodeURIComponent(form.message)}`;

  return (
    <section
      id="contact"
      aria-labelledby="contact-title"
      className="bg-accent text-primary [color-scheme:light]"
    >
      <div
        className={`${styles.paddingX} mx-auto grid max-w-[90rem] gap-x-16 gap-y-10 pt-20 lg:grid-cols-2 lg:pt-28`}
      >
        <div className="flex flex-col">
          <h2
            id="contact-title"
            className="text-section font-extrabold [font-stretch:75%]"
          >
            Let’s talk
          </h2>
          <p className="mt-5 max-w-[40ch] text-lg leading-snug">
            Hiring, or have a project in mind? Write to me here or at{" "}
            <a href={`mailto:${contact.email}`} className={textLink}>
              {contact.email}
            </a>
            .
          </p>
          <ul className="mt-5 flex gap-6 text-lg">
            {contact.profiles.map(({ label, href }) => (
              <li key={href}>
                <a
                  href={href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className={`inline-flex min-h-11 items-center ${textLink}`}
                >
                  {label}
                </a>
              </li>
            ))}
          </ul>
          <img
            src="/avatar/ziya.webp"
            alt=""
            loading="lazy"
            className="mt-auto hidden w-[26rem] max-w-full self-center pt-6 lg:block"
          />
        </div>

        <form onSubmit={handleSubmit} className="space-y-6 pb-16 lg:pb-28">
          <label className="block font-bold">
            Your name
            <input
              type="text"
              name="name"
              autoComplete="name"
              required
              value={form.name}
              onChange={handleChange}
              className={field}
            />
          </label>
          <label className="block font-bold">
            Your email
            <input
              type="email"
              name="email"
              autoComplete="email"
              required
              value={form.email}
              onChange={handleChange}
              className={field}
            />
          </label>
          <label className="block font-bold">
            Message
            <textarea
              name="message"
              rows={6}
              required
              value={form.message}
              onChange={handleChange}
              className={`${field} resize-y`}
            />
          </label>
          <button
            type="submit"
            aria-disabled={status === "sending"}
            className="inline-flex min-h-12 items-center rounded-full bg-primary px-7 font-semibold text-white-100 transition-transform duration-200 ease-out hover:-translate-y-0.5 active:translate-y-0 aria-disabled:opacity-70"
          >
            {status === "sending" ? "Sending…" : "Send message"}
          </button>
          <p role="status" className="min-h-[1.75rem] text-lg font-medium">
            {status === "sent" && "Message sent. I will write back to you soon."}
            {status === "failed" && (
              <>
                Your message was not sent.{" "}
                <a href={mailto} className={textLink}>
                  Send it from your email app
                </a>{" "}
                instead.
              </>
            )}
          </p>
        </form>
      </div>
      <footer className="bg-primary text-secondary">
        <p className={`${styles.paddingX} mx-auto max-w-[90rem] py-6`}>
          © {new Date().getFullYear()} Ziya Özgül
        </p>
      </footer>
    </section>
  );
};

export default Contact;
