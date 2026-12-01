import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { FileText } from "lucide-react";
import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { Alert, Button, Field } from "../components/ui";
import { Logo } from "../components/Logo";

type Mode = "login" | "register";
type Errors = Partial<Record<"email" | "password" | "first_name" | "last_name", string>>;

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function validate(mode: Mode, values: Record<string, string>): Errors {
  const errors: Errors = {};
  if (!values.email.trim()) errors.email = "Enter your email.";
  else if (!EMAIL_RE.test(values.email.trim())) errors.email = "Enter a valid email address.";
  if (!values.password) errors.password = "Enter your password.";
  else if (mode === "register" && values.password.length < 8) errors.password = "Use at least 8 characters.";
  return errors;
}

export function AuthPage({ mode }: { mode: Mode }) {
  const { login, register } = useAuth();
  const [values, setValues] = useState({ email: "", password: "", first_name: "", last_name: "" });
  const [errors, setErrors] = useState<Errors>({});
  const [formError, setFormError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const isLogin = mode === "login";

  const set = (key: keyof typeof values) => (event: { target: { value: string } }) => {
    setValues((v) => ({ ...v, [key]: event.target.value }));
    if (errors[key]) setErrors((e) => ({ ...e, [key]: undefined }));
  };

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const found = validate(mode, values);
    setErrors(found);
    setFormError("");
    if (Object.keys(found).length) return;

    setSubmitting(true);
    try {
      if (isLogin) await login(values.email.trim(), values.password);
      else await register({ ...values, email: values.email.trim() });
    } catch (error) {
      if (error instanceof ApiError) {
        const fieldErrors: Errors = {};
        for (const key of ["email", "password", "first_name", "last_name"] as const) {
          if (error.fields[key]) fieldErrors[key] = error.fields[key][0];
        }
        setErrors(fieldErrors);
        if (!Object.keys(fieldErrors).length) setFormError(error.message);
      } else {
        setFormError("Something went wrong. Try again.");
      }
      setSubmitting(false);
    }
  }

  return (
    <div className="auth">
      <main className="auth__main">
        <div className="auth__form-wrap">
          <Logo />
          <h1 className="auth__title">{isLogin ? "Log in to your knowledge base" : "Create your account"}</h1>
          <p className="auth__lead">
            {isLogin
              ? "Ask questions about your team's documents and see the exact page every answer comes from."
              : "Upload your documents, then ask questions in plain language. Free to try."}
          </p>

          <form className="auth__form" onSubmit={onSubmit} noValidate>
            {formError && <Alert title={formError} />}
            {!isLogin && (
              <div className="field-row">
                <Field label="First name" name="first_name" autoComplete="given-name" value={values.first_name} onChange={set("first_name")} error={errors.first_name} />
                <Field label="Last name" name="last_name" autoComplete="family-name" value={values.last_name} onChange={set("last_name")} error={errors.last_name} />
              </div>
            )}
            <Field
              label="Email"
              name="email"
              type="email"
              autoComplete="email"
              value={values.email}
              onChange={set("email")}
              error={errors.email}
              autoFocus
            />
            <Field
              label="Password"
              name="password"
              type="password"
              autoComplete={isLogin ? "current-password" : "new-password"}
              value={values.password}
              onChange={set("password")}
              error={errors.password}
              hint={isLogin ? undefined : "At least 8 characters, not only numbers."}
            />
            <Button type="submit" variant="primary" size="lg" loading={submitting} className="auth__submit">
              {isLogin ? "Log in" : "Create account"}
            </Button>
          </form>

          <p className="auth__switch">
            {isLogin ? "New here? " : "Already have an account? "}
            <Link to={isLogin ? "/register" : "/login"}>{isLogin ? "Create an account" : "Log in"}</Link>
          </p>
        </div>
      </main>

      <aside className="auth__showcase" aria-hidden>
        <div className="showcase">
          <p className="showcase__q">How long do customers have to request a refund?</p>
          <div className="showcase__a">
            <p>
              Customers can request a full refund within 30 days of purchase
              <span className="cite cite--static">1</span>. After that, annual plans are refunded pro rata
              <span className="cite cite--static">2</span>.
            </p>
          </div>
          <div className="showcase__source">
            <div className="showcase__source-head">
              <FileText size={15} />
              <span>Refund policy.pdf</span>
              <span className="showcase__page">Page 3</span>
            </div>
            <p className="source-text">
              Customers may cancel and receive <mark>a full refund within 30 days of the purchase date</mark>, no
              questions asked.
            </p>
          </div>
          <p className="showcase__caption">Every answer links to the page it came from.</p>
        </div>
      </aside>
    </div>
  );
}
