import { Component, ErrorInfo, ReactNode } from "react";

type Props = {
  children: ReactNode;
  fallback?: ReactNode;
};

type State = {
  hasError: boolean;
  error: Error | null;
};

/**
 * Error boundary that catches stale Cesium viewer access errors
 * (e.g. "can't access property scene, this._cesiumWidget is undefined")
 * so they don't crash the whole app during logout/navigation.
 */
export class CesiumErrorBoundary extends Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.warn("[CesiumErrorBoundary] caught:", error.message, info.componentStack);
  }

  render() {
    if (this.state.hasError) {
      return (
        this.props.fallback ?? (
          <div className="flex h-full w-full items-center justify-center bg-slate-900 text-slate-400">
            <p>3D viewer encountered an error. Please reload or navigate away.</p>
          </div>
        )
      );
    }
    return this.props.children;
  }
}
