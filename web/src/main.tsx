import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Board } from "./app/Board";
import { Check } from "./app/Check";
import { Dashboard } from "./app/Dashboard";
import { History } from "./app/History";
import { Shell } from "./app/Shell";
import { Landing } from "./landing/Landing";
import "./styles/tokens.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/app" element={<Shell />}>
          <Route index element={<Dashboard />} />
          <Route path="inspect" element={<Check />} />
          <Route path="history" element={<History />} />
          <Route path="board" element={<Board />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  </StrictMode>,
);
