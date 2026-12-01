import type { ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Check, ChevronsUpDown, LayoutGrid, LogOut } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { useWorkspaces } from "../api/queries";
import type { Workspace } from "../api/types";
import { displayName, initials } from "../lib/format";
import { Logo } from "./Logo";
import { Menu } from "./Menu";

export function AppHeader({ current, start }: { current?: Workspace; start?: ReactNode }) {
  return (
    <header className="app-header">
      {start}
      <Link to="/" className="app-header__home" aria-label="Knowledge Hub, all workspaces">
        <Logo compact={Boolean(current)} />
      </Link>
      {current && <WorkspaceSwitcher current={current} />}
      <div className="app-header__spacer" />
      <UserMenu />
    </header>
  );
}

function WorkspaceSwitcher({ current }: { current: Workspace }) {
  const { data } = useWorkspaces();
  const navigate = useNavigate();
  return (
    <Menu
      label={`Workspace: ${current.name}. Switch workspace`}
      className="ws-switcher"
      trigger={
        <>
          <span className="ws-switcher__avatar" aria-hidden>
            {current.name.slice(0, 1).toUpperCase()}
          </span>
          <span className="ws-switcher__name">{current.name}</span>
          <ChevronsUpDown size={15} aria-hidden className="ws-switcher__chevron" />
        </>
      }
    >
      {(close) => (
        <>
          <p className="menu__heading">Workspaces</p>
          <ul className="menu__list">
            {(data ?? [current]).map((ws) => (
              <li key={ws.id}>
                <button
                  type="button"
                  className="menu__item"
                  aria-current={ws.id === current.id || undefined}
                  onClick={() => {
                    close();
                    navigate(`/w/${ws.id}`);
                  }}
                >
                  <span className="ws-switcher__avatar ws-switcher__avatar--sm" aria-hidden>
                    {ws.name.slice(0, 1).toUpperCase()}
                  </span>
                  <span className="menu__item-text">{ws.name}</span>
                  {ws.id === current.id && <Check size={15} aria-hidden />}
                </button>
              </li>
            ))}
          </ul>
          <div className="menu__sep" />
          <button
            type="button"
            className="menu__item"
            onClick={() => {
              close();
              navigate("/");
            }}
          >
            <LayoutGrid size={15} aria-hidden />
            <span className="menu__item-text">All workspaces</span>
          </button>
        </>
      )}
    </Menu>
  );
}

function UserMenu() {
  const { user, logout } = useAuth();
  if (!user) return null;
  return (
    <Menu label="Account menu" align="end" trigger={<span className="avatar">{initials(user)}</span>}>
      {(close) => (
        <>
          <div className="menu__user">
            <p className="menu__user-name">{displayName(user)}</p>
            <p className="menu__user-email">{user.email}</p>
          </div>
          <div className="menu__sep" />
          <button
            type="button"
            className="menu__item"
            onClick={() => {
              close();
              void logout();
            }}
          >
            <LogOut size={15} aria-hidden />
            <span className="menu__item-text">Log out</span>
          </button>
        </>
      )}
    </Menu>
  );
}
