import { Card } from "../components/Card";
import { ChatPanel } from "../components/ChatPanel";

export function AssistantPage() {
  return (
    <div className="stack">
      <section className="hero">
        <h1>AI assistant</h1>
        <p className="hero-meta">
          Ask about recorded accident counts or request a severity category prediction. Statistics and predictions are retrieved from the project API, not estimated by the language model.
        </p>
      </section>
      <Card title="Conversation">
        <ChatPanel />
      </Card>
    </div>
  );
}
