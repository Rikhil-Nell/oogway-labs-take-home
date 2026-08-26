import { LogOut, MessageSquare, Plus, Trash2 } from "lucide-react";
import type { Session, User } from "@/lib/api";

type Props = {
  user: User;
  sessions: Session[];
  activeId: string | null;
  onCreate: () => void;
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
  onLogout: () => void;
};

export default function Sidebar(props: Props) {
  return (
    <aside className="sidebar">
      <div className="sidebar-brand">
        <div className="logo-orb">L</div>
        <div>
          <strong>Lenny</strong>
          <span>Growth assistant</span>
        </div>
      </div>

      <button className="new-chat" onClick={props.onCreate}>
        <Plus size={17} /> New research
      </button>

      <div className="session-label">Recent conversations</div>
      <nav className="session-list" aria-label="Conversations">
        {props.sessions.map((session) => (
          <div
            className={`session-row ${props.activeId === session.id ? "active" : ""}`}
            key={session.id}
          >
            <button onClick={() => props.onSelect(session.id)}>
              <MessageSquare size={15} />
              <span>{session.title || "Untitled research"}</span>
            </button>
            <button
              className="delete-session"
              aria-label={`Delete ${session.title || "conversation"}`}
              onClick={() => props.onDelete(session.id)}
            >
              <Trash2 size={14} />
            </button>
          </div>
        ))}
        {!props.sessions.length && (
          <p className="sidebar-empty">Your research threads will appear here.</p>
        )}
      </nav>

      <div className="sidebar-user">
        <div className="avatar">{(props.user.display_name || props.user.username)[0].toUpperCase()}</div>
        <div>
          <strong>{props.user.display_name || props.user.username}</strong>
          <span>@{props.user.username}</span>
        </div>
        <button aria-label="Sign out" onClick={props.onLogout}><LogOut size={16} /></button>
      </div>
    </aside>
  );
}
