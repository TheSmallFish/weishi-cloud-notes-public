const NOTICE_DURATION_MS: number = 4500;

export class NoticeTimer {
  private handle: number = -1;
  private active: boolean = false;

  start(): void {
    this.active = true;
  }

  schedule(callback: () => void): void {
    this.clear();
    if (!this.active) return;
    this.handle = setTimeout(() => { this.handle = -1; callback(); }, NOTICE_DURATION_MS);
  }

  clear(): void {
    if (this.handle >= 0) clearTimeout(this.handle);
    this.handle = -1;
  }

  stop(): void {
    this.active = false;
    this.clear();
  }
}
