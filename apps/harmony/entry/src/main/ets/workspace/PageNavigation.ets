const NAV_GAP: number = 8;

@Component
export struct PageNavigation {
  @Prop page: number = 1;
  @Prop hasNext: boolean = false;
  @Prop busy: boolean = false;
  onPrevious: () => void = () => {};
  onNext: () => void = () => {};

  build() {
    Row({ space: NAV_GAP }) {
      Button($r('app.string.people_previous')).enabled(this.page > 1 && !this.busy)
        .onClick(() => { this.onPrevious(); })
      Text($r('app.string.people_page_number', this.page)).fontSize(13).layoutWeight(1)
        .textAlign(TextAlign.Center).fontColor($r('app.color.account_muted'))
      Button($r('app.string.people_next')).enabled(this.hasNext && !this.busy)
        .onClick(() => { this.onNext(); })
    }.width('100%')
  }
}
