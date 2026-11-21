export default function Home() {
  return (
    <main className="flex flex-1 items-center justify-center p-6 font-sans">
      <section className="w-full max-w-xl rounded-lg border border-border bg-surface p-8">
        <p className="font-mono text-xs uppercase tracking-widest text-muted-foreground">
          CeylonGate
        </p>
        <h1 className="mt-2 text-2xl font-semibold tracking-tight text-foreground">
          Sovereign Government Platform
        </h1>
        <p className="mt-3 text-sm leading-6 text-muted-foreground">
          CeylonGate sovereign government platform base scaffold is ready.
        </p>
        <div className="mt-6 flex items-center gap-2 text-sm text-success">
          <span className="inline-block h-2 w-2 rounded-full bg-success" aria-hidden="true" />
          <span>Platform status: Ready</span>
        </div>
      </section>
    </main>
  );
}
