import { CornerDownLeft, Send } from "lucide-react";
import { useState, type KeyboardEvent } from "react";
import { Button } from "../common/Button";

interface ChatInputProps {
  onSend: (text: string) => void;
  disabled?: boolean;
  placeholder?: string;
}

export function ChatInput({
  onSend,
  disabled = false,
  placeholder = "Tell MemoryMesh something worth remembering…",
}: ChatInputProps) {
  const [value, setValue] = useState("");

  const submit = () => {
    const trimmed = value.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setValue("");
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      submit();
    }
  };

  return (
    <div className="border-t border-line bg-card p-3">
      <div className="rounded-md border border-line bg-surface p-2 transition-colors focus-within:border-line-strong focus-within:ring-1 focus-within:ring-accent">
        <label htmlFor="chat-composer" className="sr-only">
          Message MemoryMesh
        </label>
        <textarea
          id="chat-composer"
          value={value}
          onChange={(event) => setValue(event.target.value)}
          onKeyDown={handleKeyDown}
          rows={2}
          placeholder={placeholder}
          className="w-full resize-none bg-transparent px-1.5 py-1 text-[13px] leading-6 text-ink placeholder:text-faint focus:outline-none"
          aria-describedby="chat-composer-hint"
        />
        <div className="flex items-center justify-between gap-2 px-1.5">
          <p id="chat-composer-hint" className="flex items-center gap-1 text-[10px] text-faint">
            <CornerDownLeft className="h-3 w-3" aria-hidden="true" />
            Enter to send · Shift + Enter for a new line
          </p>
          <Button
            variant="primary"
            size="sm"
            onClick={submit}
            disabled={!value.trim() || disabled}
            icon={<Send className="h-3.5 w-3.5" />}
          >
            Send
          </Button>
        </div>
      </div>
    </div>
  );
}
