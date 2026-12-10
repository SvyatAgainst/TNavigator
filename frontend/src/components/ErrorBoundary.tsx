import { Component, type ReactNode } from 'react';

export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  componentDidCatch() {
    console.error('Ошибка отображения интерфейса Т-Навигации');
  }

  render() {
    if (this.state.failed) {
      return (
        <section className="panel" role="alert">
          <h1>Не удалось открыть этот экран</h1>
          <button className="btn auto" onClick={() => this.setState({ failed: false })}>Повторить</button>
        </section>
      );
    }
    return this.props.children;
  }
}
