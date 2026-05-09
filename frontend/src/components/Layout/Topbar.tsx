import { useNavigate } from "react-router-dom";

import { Button } from "../UI/Button";
import { useAuthStore } from "../../store/authStore";

export function Topbar() {
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);
  const logout = useAuthStore((state) => state.logout);

  const handleLogout = () => {
    logout();
    // BUG 5 fix — let Cesium viewer unmount before route change
    setTimeout(() => navigate("/login"), 50);
  };

  return (
    <header className="flex h-16 items-center justify-between border-b bg-card px-4 text-card-foreground">
      <h1 className="text-lg font-semibold">5G Net Planner</h1>
      <div className="flex items-center gap-3">
        <span className="text-sm text-muted-foreground">{user?.email}</span>
        <Button variant="secondary" onClick={handleLogout}>
          Logout
        </Button>
      </div>
    </header>
  );
}
