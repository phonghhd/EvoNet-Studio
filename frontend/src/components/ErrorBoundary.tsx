import { Component, type ComponentChildren } from "preact";
import { translateKey } from "../i18n";

interface ErrorBoundaryProps {
  name?: string;
  children?: ComponentChildren;
}

interface ErrorBoundaryState {
  hasError: boolean;
  errorMessage: string;
}

export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = {
    hasError: false,
    errorMessage: "",
  };

  static getDerivedStateFromError(error: unknown): ErrorBoundaryState {
    const msg = error instanceof Error ? error.message : String(error || "Unknown UI error");
    return {
      hasError: true,
      errorMessage: msg,
    };
  }

  componentDidCatch(error: unknown): void {
    const label = this.props.name || "StudioView";
    if (typeof console !== "undefined" && typeof console.error === "function") {
      console.error(`[EvoNet-Studio ErrorBoundary:${label}]`, error);
    }
  }

  private handleReset = (): void => {
    this.setState({ hasError: false, errorMessage: "" });
  };

  render() {
    if (this.state.hasError) {
      const panelName = this.props.name || translateKey("err.boundary.default_name");
      return (
        <div class="card error-boundary-card" role="alert">
          <h3 class="card-title">
            {translateKey("err.boundary.title_prefix")} {panelName}
          </h3>
          <p class="subtitle">{translateKey("err.boundary.subtitle")}</p>
          <pre class="console">
            {this.state.errorMessage || translateKey("err.boundary.unknown")}
          </pre>
          <div class="btn-row">
            <button type="button" class="btn btn-outline" onClick={this.handleReset}>
              {translateKey("err.boundary.retry")}
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
