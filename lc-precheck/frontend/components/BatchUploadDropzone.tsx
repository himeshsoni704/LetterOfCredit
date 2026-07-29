"use client";

import { useCallback, useState } from "react";
import { Upload, Files } from "lucide-react";
import clsx from "clsx";

interface BatchUploadDropzoneProps {
  accept?: string;
  label?: string;
  onFiles: (files: File[]) => void;
  disabled?: boolean;
}

export function BatchUploadDropzone({
  accept = ".pdf,.png,.jpg,.jpeg,.txt",
  label = "Drag and drop all files (LC + supporting docs) here or click to browse",
  onFiles,
  disabled,
}: BatchUploadDropzoneProps) {
  const [dragging, setDragging] = useState(false);

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault();
      setDragging(false);
      if (disabled) return;
      const files = Array.from(e.dataTransfer.files);
      if (files.length > 0) onFiles(files);
    },
    [disabled, onFiles]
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
        "flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed p-12 transition duration-200",
        dragging
          ? "border-brand-500 bg-brand-50/50 scale-[1.01]"
          : "border-slate-300 bg-white hover:border-brand-400 hover:bg-slate-50/50",
        disabled && "cursor-not-allowed opacity-50"
      )}
    >
      <div className="relative mb-4 flex items-center justify-center">
        <Files className="h-12 w-12 text-slate-400" />
        <Upload className="absolute h-5 w-5 text-brand-600 bg-white rounded-full p-0.5 -bottom-1 -right-1 shadow-sm" />
      </div>
      <span className="text-sm font-semibold text-slate-700 text-center px-4">{label}</span>
      <span className="mt-2 text-xs text-slate-400">Supports PDF, TXT, PNG, JPG (up to 10MB each)</span>
      <input
        type="file"
        multiple
        accept={accept}
        className="hidden"
        disabled={disabled}
        onChange={(e) => {
          const files = e.target.files ? Array.from(e.target.files) : [];
          if (files.length > 0) onFiles(files);
        }}
      />
    </label>
  );
}
