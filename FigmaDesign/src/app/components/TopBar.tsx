import { ChevronRight, FileText, Settings, User } from 'lucide-react';

export function TopBar() {
  return (
    <div className="h-12 bg-[#161A1F] border-b border-[#2A2F38] flex items-center justify-between px-4">
      {/* Logo */}
      <div className="flex items-center gap-3">
        <div className="w-8 h-8 bg-gradient-to-br from-[#3B8AFF] to-[#00C9A0] rounded flex items-center justify-center">
          <span className="text-white text-sm font-bold">5G</span>
        </div>
        <span className="text-white font-semibold">NetPlan Pro</span>
      </div>

      {/* Breadcrumb */}
      <div className="flex items-center gap-2 text-[13px]">
        <span className="text-[#8B92A0]">Metro Networks</span>
        <ChevronRight className="w-4 h-4 text-[#4A5160]" />
        <span className="text-white">Downtown Deployment Q2</span>
      </div>

      {/* Actions */}
      <div className="flex items-center gap-3">
        <button className="px-3 py-1.5 bg-[#3B8AFF] text-white rounded hover:bg-[#3479E6] flex items-center gap-2 text-[13px]">
          <FileText className="w-4 h-4" />
          Export PDF
        </button>
        <button className="w-8 h-8 bg-[#1E2329] rounded flex items-center justify-center hover:bg-[#252B33] text-[#8B92A0]">
          <Settings className="w-4 h-4" />
        </button>
        <button className="w-8 h-8 bg-[#1E2329] rounded-full flex items-center justify-center hover:bg-[#252B33] text-[#8B92A0]">
          <User className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}
