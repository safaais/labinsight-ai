import ChatPanel from "../components/chat/ChatPanel";

export default function AIAssistant() {
  return (
    <div className="flex h-[calc(100vh-4rem)] flex-col">
      <header className="mb-4">
        <h1 className="font-display text-2xl font-semibold text-ink">AI Assistant</h1>
        <p className="mt-1 text-sm text-muted">
          Answers are grounded in your data and a small curated reference set — never invented,
          and never a diagnosis.
        </p>
      </header>
      <div className="flex-1">
        <ChatPanel />
      </div>
    </div>
  );
}
