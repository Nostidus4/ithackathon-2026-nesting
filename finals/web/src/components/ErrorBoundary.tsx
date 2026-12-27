import { Component, type ErrorInfo, type ReactNode } from "react";
import { RotateCcw } from "lucide-react";
import { Button } from "./ui";

interface Props {
  children: ReactNode;
  label?: string;
  full?: boolean;
  onReset?: () => void;
}
/** A crash in one part of the screen shows a short message and a "Thử lại" button instead of a blank page. */
export class ErrorBoundary extends Component<Props, { error: Error | null }> {
  state = { error: null as Error | null };
  static getDerivedStateFromError(error: Error) {
    return { error };
  }
  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("ErrorBoundary", this.props.label, error, info.componentStack);
  }
  retry = () => {
    this.props.onReset?.();
    this.setState({ error: null });
  };
  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div
        role="alert"
        className={this.props.full ? "mx-auto mt-16 max-w-md p-4" : "mx-auto max-w-[1100px] p-4"}
        data-testid="error-boundary"
      >
        <div className="card space-y-2 p-4">
          <h2 className="text-[15px] font-semibold">
            {this.props.label ? `Phần "${this.props.label}" gặp lỗi` : "Ứng dụng gặp lỗi"}
          </h2>
          <p className="text-[13px] text-muted">
            Có lỗi khi hiển thị. Dữ liệu của bạn vẫn còn. Bấm Thử lại; nếu vẫn lỗi, hãy tải lại trang.
          </p>
          <p className="break-words font-mono text-[12px] text-muted">
            {String(this.state.error.message || this.state.error).slice(0, 200)}
          </p>
          <div className="flex gap-2">
            <Button variant="primary" onClick={this.retry} icon={<RotateCcw size={14} />}>
              Thử lại
            </Button>
            {this.props.full && <Button onClick={() => location.reload()}>Tải lại trang</Button>}
          </div>
        </div>
      </div>
    );
  }
}
