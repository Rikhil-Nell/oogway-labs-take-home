import { Cpu, Sparkles } from "lucide-react";
import type { LlmProviderOption, User } from "@/lib/api";

type Props = {
  user: User;
  options: LlmProviderOption[];
  busy?: boolean;
  onChange: (provider: "llamacpp" | "anthropic") => Promise<void>;
};

export default function ProviderToggle({ user, options, busy, onChange }: Props) {
  const active = user.llm_provider;

  return (
    <div className="provider-toggle" role="group" aria-label="LLM provider">
      {options.map((option) => {
        const selected = active === option.id;
        const disabled = busy || !option.available;
        return (
          <button
            key={option.id}
            type="button"
            className={selected ? "selected" : undefined}
            disabled={disabled}
            title={
              option.available
                ? option.model
                : "Add ANTHROPIC_API_KEY on the server to enable Claude"
            }
            onClick={() => onChange(option.id)}
          >
            {option.id === "anthropic" ? <Sparkles size={13} /> : <Cpu size={13} />}
            <span>{option.label}</span>
          </button>
        );
      })}
    </div>
  );
}
