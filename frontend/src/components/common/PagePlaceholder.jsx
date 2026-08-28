export default function PagePlaceholder({ title, description }) {
  return (
    <section className="mx-auto max-w-3xl px-6 py-16">
      <h1 className="text-2xl font-semibold text-zinc-100">{title}</h1>
      <p className="mt-2 text-zinc-400">{description}</p>
      <div className="mt-6 rounded-lg border border-zinc-800 bg-zinc-900/40 p-4 text-sm text-zinc-500">
        Page scaffold created. Functionality lands in a later phase.
      </div>
    </section>
  )
}
