import React, { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import Sidebar from "./components/Sidebar";
import { useAirPilot } from "./hooks/useAirPilot";
import Dashboard from "./pages/Dashboard";
import LiveCamera from "./pages/LiveCamera";
import GestureControls from "./pages/GestureControls";
import ControlModes from "./pages/ControlModes";
import CustomGestures from "./pages/CustomGestures";
import Calibration from "./pages/Calibration";
import ActivityHistory from "./pages/ActivityHistory";
import Settings from "./pages/Settings";

export default function App() {
  const [activePage, setActivePage] = useState("dashboard");
  const {
    status,
    backendConnected,
    cameraMode,
    settings,
    calibration,
    mappings,
    gestureOptions,
    actionOptions,
    history,
    toast,
    actions,
  } = useAirPilot();

  const renderPage = () => {
    switch (activePage) {
      case "dashboard":
        return (
          <Dashboard
            status={status}
            backendConnected={backendConnected}
            cameraMode={cameraMode}
            settings={settings}
            history={history}
            actions={actions}
          />
        );
      case "camera":
        return (
          <LiveCamera
            status={status}
            cameraMode={cameraMode}
            settings={settings}
            actions={actions}
          />
        );
      case "gestures":
        return <GestureControls status={status} />;
      case "modes":
        return <ControlModes status={status} actions={actions} />;
      case "custom":
        return (
          <CustomGestures
            mappings={mappings}
            gestureOptions={gestureOptions}
            actionOptions={actionOptions}
            actions={actions}
          />
        );
      case "calibration":
        return (
          <Calibration
            status={status}
            cameraMode={cameraMode}
            settings={settings}
            calibration={calibration}
            actions={actions}
          />
        );
      case "history":
        return <ActivityHistory history={history} actions={actions} />;
      case "settings":
        return (
          <Settings status={status} settings={settings} actions={actions} />
        );
      default:
        return null;
    }
  };

  return (
    <div className="airpilot-grid-bg flex h-screen w-screen overflow-hidden bg-void text-slate-100">
      <Sidebar
        activePage={activePage}
        onNavigate={setActivePage}
        backendConnected={backendConnected}
        controlActive={status.control_active}
      />

      <main className="relative flex-1 overflow-y-auto px-6 py-6 lg:px-8">
        <AnimatePresence mode="wait">
          <motion.div
            key={activePage}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.18, ease: "easeOut" }}
            className="mx-auto max-w-7xl"
          >
            {renderPage()}
          </motion.div>
        </AnimatePresence>

        {/* Live Toast Notification */}
        <AnimatePresence>
          {toast && (
            <motion.div
              key={toast.id}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: 10 }}
              className={`fixed bottom-6 right-6 z-50 rounded-xl border px-4 py-2.5 text-sm font-medium shadow-xl backdrop-blur-xl ${
                toast.type === "error"
                  ? "border-rose-500/50 bg-rose-950/90 text-rose-200"
                  : toast.type === "success"
                  ? "border-cyan-400/50 bg-slate-900/90 text-cyan-200"
                  : "border-slate-700 bg-slate-900/90 text-slate-200"
              }`}
            >
              {toast.message}
            </motion.div>
          )}
        </AnimatePresence>
      </main>
    </div>
  );
}
