"use client";

import { useCallback, useState } from "react";
import { Upload } from "lucide-react";
import clsx from "clsx";

interface UploadDropzoneProps {
  accept?: string;
  label?: string;
  onFile: (file: File) => void;
  disabled?: boolean;
}

export function UploadDropzone({
  accept = ".pdf,.png,.jpg,.jpeg",
  label = "Drop a PDF here or click to browse",
  onFile,
  disabled,
}: UploadDropzoneProps) {
  const [dragging, setDragging] = useState(false);

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragging(false);
      if (disabled) return;
      const file = e.dataTransfer.files[0];
      if (file) onFile(file);
    },
    [disabled, onFile]
  );

  return (
    <label
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      className={clsx(
        "flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed p-10 transition",
        dragging ? "border-brand-500 bg-brand-50" : "border-slate-300 bg-white hover:border-brand-400",
        disabled && "cursor-not-allowed opacity-50"
      )}
    >
      <Upload className="mb-3 h-10 w-10 text-slate-400" />
      <span className="text-sm font-medium text-slate-700">{label}</span>
      <span className="mt-1 text-xs text-slate-500">PDF preferred</span>
      <input
        type="file"
        accept={accept}
        className="hidden"
        disabled={disabled}
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) onFile(file);
        }}
      />
    </label>
  );
}
