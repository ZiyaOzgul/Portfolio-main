/* eslint-disable react/prop-types -- project has no prop-types */

// Horizontal bars in the card's own ink; only the final method is solid. Every bar carries its value.
const BenchmarkChart = ({ chart: { title, note, bars }, open }) => (
  <figure
    className="tilt-float px-6 pb-8 [--depth:8px] sm:px-9 lg:flex lg:h-[35rem] xl:h-[33rem] lg:flex-col lg:justify-center lg:pb-0 lg:pl-0"
  >
    <div
      className={`transition-transform duration-700 ease-out motion-reduce:transition-none ${
        open ? "lg:-translate-y-32 xl:-translate-y-28" : ""
      }`}
    >
      <figcaption className="pr-14">
        <span className="block text-2xl font-extrabold leading-tight">{title}</span>
        <span className="mt-1 block text-sm font-medium">{note}</span>
      </figcaption>
      <dl className="mt-5 space-y-3">
        {bars.map(({ label, value }, index) => (
          <div key={label} className="lg:flex lg:items-center lg:gap-4">
            <dt className="text-sm font-semibold lg:w-28 lg:shrink-0 lg:leading-tight xl:w-44 xl:text-base">{label}</dt>
            <dd className="mt-1 flex flex-1 items-center gap-3 lg:mt-0">
              <span className="h-5 flex-1 lg:h-8">
                <span
                  aria-hidden="true"
                  className={`block h-full rounded-r bg-primary ${
                    index === bars.length - 1 ? "" : "opacity-40"
                  }`}
                  style={{ width: `${value}%` }}
                />
              </span>
              <span className="w-12 text-right text-lg font-bold tabular-nums">
                {Math.round(value)}%
              </span>
            </dd>
          </div>
        ))}
      </dl>
    </div>
  </figure>
);

export default BenchmarkChart;
