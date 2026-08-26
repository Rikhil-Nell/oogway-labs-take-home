import { LogOut, MessageSquare, PanelLeftClose, PanelLeftOpen, Plus, Trash2 } from "lucide-react";
import type { Session, User } from "@/lib/api";
import LennyMark from "./LennyMark";

type Props = {
  user: User;
  sessions: Session[];
  activeId: string | null;
  collapsed: boolean;
  onToggleCollapse: () => void;
  onCreate: () => void;
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
  onLogout: () => void;
};

export default function Sidebar(props: Props) {
  return (
    <aside className={`sidebar ${props.collapsed ? "collapsed" : ""}`}>
      <div className="sidebar-brand">
        <span className="logo-orb">
          <LennyMark size={30} />
        </span>
        <div className="brand-text">
          <strong>Lenny</strong>
          <span>Growth assistant</span>
        </div>
        <button
          className="collapse-btn"
          aria-label={props.collapsed ? "Expand sidebar" : "Collapse sidebar"}
          title={props.collapsed ? "Expand" : "Collapse"}
          onClick={props.onToggleCollapse}
        >
          {props.collapsed ? <PanelLeftOpen size={17} /> : <PanelLeftClose size={17} />}
        </button>
      </div>

      <button className="new-chat" onClick={props.onCreate} title="New research">
        <Plus size={17} />
        <span>New research</span>
      </button>

      <div className="session-label">Recent conversations</div>
      <nav className="session-list" aria-label="Conversations">
        {props.sessions.map((session) => (
          <div
            className={`session-row ${props.activeId === session.id ? "active" : ""}`}
            key={session.id}
          >
            <button onClick={() => props.onSelect(session.id)} title={session.title || "Untitled research"}>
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
        <div className="brand-text">
          <strong>{props.user.display_name || props.user.username}</strong>
          <span>@{props.user.username}</span>
        </div>
        <button aria-label="Sign out" title="Sign out" onClick={props.onLogout}><LogOut size={16} /></button>
      </div>
    </aside>
  );
}
