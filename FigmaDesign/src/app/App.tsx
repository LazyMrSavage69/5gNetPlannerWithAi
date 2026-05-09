import { useState } from 'react';
import { TopBar } from './components/TopBar';
import { LeftSidebar } from './components/LeftSidebar';
import { MapCanvas } from './components/MapCanvas';
import { RightPanel } from './components/RightPanel';
import { NewProjectModal } from './components/NewProjectModal';

export default function App() {
  const [showNewProjectModal, setShowNewProjectModal] = useState(false);

  return (
    <div className="size-full flex flex-col bg-[#0D0F12]">
      <TopBar />
      <div className="flex-1 flex overflow-hidden">
        <LeftSidebar />
        <MapCanvas />
        <RightPanel />
      </div>
      <NewProjectModal
        isOpen={showNewProjectModal}
        onClose={() => setShowNewProjectModal(false)}
      />
    </div>
  );
}