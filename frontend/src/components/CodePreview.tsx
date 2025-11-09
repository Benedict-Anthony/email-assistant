interface CodePreviewProps {
  code: string;
}

export default function CodePreview({ code }: CodePreviewProps) {
  return (
    <div className="rounded-lg sm:rounded-xl border border-slate-700 bg-slate-900 overflow-hidden shadow-2xl">
      <div className="flex items-center justify-between px-3 sm:px-4 py-2 sm:py-3 bg-slate-800 border-b border-slate-700">
        <div className="flex items-center gap-2 sm:gap-3">
          <div className="flex gap-1 sm:gap-1.5">
            <div className="w-2.5 h-2.5 sm:w-3 sm:h-3 rounded-full bg-red-500" />
            <div className="w-2.5 h-2.5 sm:w-3 sm:h-3 rounded-full bg-yellow-500" />
            <div className="w-2.5 h-2.5 sm:w-3 sm:h-3 rounded-full bg-green-500" />
          </div>
          <span className="text-xs font-semibold text-slate-300 tracking-wide">
            CODE PREVIEW
          </span>
        </div>
      </div>
      <pre className="p-3 sm:p-4 md:p-5 overflow-x-auto text-xs sm:text-sm leading-relaxed">
        <code className="text-emerald-400 font-mono">{code}</code>
      </pre>
    </div>
  );
}
