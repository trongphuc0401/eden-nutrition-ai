"use client";

import { useId, type ReactNode } from "react";

/** Label + control pair with a real htmlFor/id link; children receive the generated id. */
export function Field({ label, help, required = false, children }: { label: string; help?: string; required?: boolean; children: (id: string, helpId?: string) => ReactNode }) {
  const id = useId();
  const helpId = help ? `${id}-help` : undefined;
  return (
    <div>
      <label htmlFor={id} className="mb-2 block text-sm font-semibold text-strong">
        {label}
        {required && <span className="text-coral-strong" aria-hidden="true"> *</span>}
      </label>
      {children(id, helpId)}
      {help && <p id={helpId} className="mt-2 text-xs leading-5 text-muted">{help}</p>}
    </div>
  );
}

export function NumberField({ label, value, onChange, min, max, help, required = false }: { label: string; value: number; onChange: (value: number) => void; min?: number; max?: number; help?: string; required?: boolean }) {
  return <Field label={label} help={help} required={required}>{(id, helpId) => <input id={id} aria-describedby={helpId} className="field" type="number" inputMode="numeric" min={min} max={max} required={required} value={value || ""} onChange={(event) => onChange(Number(event.target.value))} />}</Field>;
}

type SelectOption = { value: string; label: string; group?: string };

export function SelectField({ label, value, options, onChange, help, placeholder = "Chọn…", required = false }: { label: string; value: string; options: SelectOption[]; onChange: (value: string) => void; help?: string; placeholder?: string; required?: boolean }) {
  const groups = Array.from(new Set(options.map((option) => option.group ?? "")));
  const hasGroups = groups.some(Boolean);
  return (
    <Field label={label} help={help} required={required}>
      {(id, helpId) => (
        <select id={id} aria-describedby={helpId} aria-required={required || undefined} required={required} className="field" value={value} onChange={(event) => onChange(event.target.value)}>
          {!value && <option value="" disabled>{placeholder}</option>}
          {hasGroups
            ? groups.map((group) => {
              const items = options.filter((option) => (option.group ?? "") === group);
              return group
                ? <optgroup key={group} label={group}>{items.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}</optgroup>
                : items.map((option) => <option key={option.value} value={option.value}>{option.label}</option>);
            })
            : options.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
        </select>
      )}
    </Field>
  );
}
