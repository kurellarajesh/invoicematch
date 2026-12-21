export default function FormField({ label, error, hint, children, ...inputProps }) {
  const id = inputProps.id || inputProps.name;
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {children || <input id={id} aria-invalid={Boolean(error)} {...inputProps} />}
      {hint && !error && <div className="hint">{hint}</div>}
      {error && <div className="err" role="alert">{error}</div>}
    </div>
  );
}
