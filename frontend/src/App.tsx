import Home from "./pages/Home";

export default function App() {
  return (
    <div className="mx-auto flex h-dvh max-w-xl flex-col">
      <header className="px-4 pt-[max(0.75rem,env(safe-area-inset-top))] pb-2">
        <h1 className="text-lg font-bold tracking-tight">הולך לרדת גשם?</h1>
      </header>
      <main className="min-h-0 flex-1">
        <Home />
      </main>
    </div>
  );
}
