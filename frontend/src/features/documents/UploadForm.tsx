import { useRef, useState, type FormEvent } from "react";
import { api, errorMessage } from "../../api/client";
import type { AppConfig } from "../../api/types";

interface Props {
  config: AppConfig;
  password: string;
  onUploaded: () => Promise<void>;
}

export function UploadForm({ config, password, onUploaded }: Props) {
  const [files, setFiles] = useState<File[]>([]);
  const [department, setDepartment] = useState(config.departments[0] ?? "");
  const [uploading, setUploading] = useState(false);
  const [errors, setErrors] = useState<string[]>([]);
  const input = useRef<HTMLInputElement>(null);

  async function upload(event: FormEvent) {
    event.preventDefault();
    setUploading(true);
    const problems: string[] = [];
    for (const file of files) {
      try {
        if (file.size > config.max_upload_mb * 1024 * 1024) {
          throw new Error(`The file is larger than ${config.max_upload_mb} MB.`);
        }
        await api.upload(file, department, password);
      } catch (problem) {
        problems.push(`${file.name}: ${errorMessage(problem)}`);
      }
    }
    setErrors(problems);
    setFiles([]);
    if (input.current) input.current.value = "";
    setUploading(false);
    await onUploaded();
  }

  return (
    <form className="upload" onSubmit={upload}>
      <label className="field">
        Files
        <input
          ref={input}
          type="file"
          multiple
          accept={config.file_types.map((type) => `.${type}`).join(",")}
          onChange={(event) => setFiles([...(event.target.files ?? [])])}
        />
        <span className="muted small">
          {config.file_types.join(", ").toUpperCase()}, up to {config.max_upload_mb} MB each
        </span>
      </label>
      <label className="field">
        Department
        <select value={department} onChange={(event) => setDepartment(event.target.value)}>
          {config.departments.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      </label>
      <button type="submit" className="button" disabled={files.length === 0 || uploading}>
        {uploading ? "Uploading…" : "Upload"}
      </button>
      {errors.length > 0 && (
        <ul className="notice notice-error upload-errors" role="alert">
          {errors.map((error) => (
            <li key={error}>{error}</li>
          ))}
        </ul>
      )}
    </form>
  );
}
