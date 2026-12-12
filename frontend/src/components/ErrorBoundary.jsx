import { Component } from 'react';
import { AlertTriangle, RotateCcw } from 'lucide-react';

export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  handleReset = () => {
    this.setState({ hasError: false });
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="mx-auto my-8 max-w-lg rounded-xl border border-[#E8C5BA] bg-white p-6 text-center">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-[#FDF3F0] text-[#7A2A18]">
            <AlertTriangle className="h-5 w-5" strokeWidth={1.75} />
          </div>
          <h2 className="mt-3 font-display text-lg font-bold text-[#18221D]">
            Something went wrong loading this view
          </h2>
          <p className="mt-1 text-sm text-[#46534D]">
            Your saved selections are safe. Please try reloading this section.
          </p>
          <button
            type="button"
            onClick={this.handleReset}
            className="mt-4 inline-flex min-h-[44px] items-center gap-2 rounded-lg bg-[#142D25] px-4 py-2 text-sm font-semibold text-white hover:bg-[#1C3D32] cursor-pointer"
          >
            <RotateCcw className="h-4 w-4" strokeWidth={1.75} />
            Try again
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}
