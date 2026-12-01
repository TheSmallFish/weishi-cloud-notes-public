const FULL: string = '100%';

@Component
export struct LaunchScreen {
  build() {
    Column({ space: 12 }) {
      Image($r('app.media.weishi_icon')).width(104).height(104).objectFit(ImageFit.Contain)
        .borderRadius(24).border({ width: 1, color: '#8CE8F1' }).clip(true)
      Text($r('app.string.EntryAbility_label')).fontSize(38).fontWeight(FontWeight.Bold)
        .letterSpacing(4).fontColor('#F6FBFF')
      Text('实验记录与数据管理').fontSize(16).letterSpacing(2).fontColor('#87DFEE')
    }.width(FULL).height(FULL).justifyContent(FlexAlign.Center).alignItems(HorizontalAlign.Center)
      .linearGradient({ angle: 150, colors: [['#1C496E', 0], ['#0B2344', 0.60], ['#081B34', 1]] })
  }
}
