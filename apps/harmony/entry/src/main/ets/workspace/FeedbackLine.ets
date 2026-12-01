const WIDTH: string = '100%';
const PADDING: number = 10;

@Component
export struct FeedbackLine {
  @Prop message: Resource | null = null;
  @Prop error: boolean = false;
  onDismiss: () => void = () => {};

  build() {
    if (this.message !== null) {
      Row({ space: PADDING }) {
        Text(this.message).fontSize(14).layoutWeight(1)
          .fontColor(this.error ? $r('app.color.account_error') : $r('app.color.account_blue'))
        Button('×', { type: ButtonType.Normal }).fontSize(20)
          .backgroundColor(Color.Transparent)
          .fontColor(this.error ? $r('app.color.account_error') : $r('app.color.account_blue'))
          .accessibilityText($r('app.string.dismiss_feedback')).onClick(() => { this.onDismiss(); })
      }.width(WIDTH).padding({ left: PADDING, right: PADDING }).borderRadius(PADDING)
        .backgroundColor(this.error ? $r('app.color.account_error_bg') : $r('app.color.account_canvas'))
    }
  }
}
