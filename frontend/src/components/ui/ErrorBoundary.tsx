import React from 'react';
import { Button, Card } from './Primitives';

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends React.Component<{ children: React.ReactNode }, State> {
  state: State = { hasError: false, message: '' };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error.message || 'Unexpected application error.' };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-cc-bg flex items-center justify-center p-6">
          <Card className="max-w-md w-full p-8 text-center">
            <h1 className="font-display text-xl font-bold text-cc-primary">CropCart encountered an error</h1>
            <p className="mt-2 text-sm text-cc-muted">{this.state.message}</p>
            <Button className="mt-5" onClick={() => window.location.reload()}>
              Reload CropCart
            </Button>
          </Card>
        </div>
      );
    }
    return this.props.children;
  }
}
