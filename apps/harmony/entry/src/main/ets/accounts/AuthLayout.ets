const FULL: string = '100%';
const WIDE_BREAKPOINT: number = 760;
const WIDE_MAX_WIDTH: number = 1180;
const COMPACT_MAX_WIDTH: number = 520;
const WIDE_INSET: number = 32;
const FORM_MAX_WIDTH: number = 410;
const MIN_WIDE_HERO_HEIGHT: number = 480;
const MAX_WIDE_HERO_HEIGHT: number = 655;
const MIN_COMPACT_HERO_HEIGHT: number = 210;
const MAX_COMPACT_HERO_HEIGHT: number = 300;

@Component
export struct AuthLayout {
  @BuilderParam content: () => void;
  @State viewportWidth: number = 0;
  @State viewportHeight: number = 0;

  private isWide(): boolean {
    return this.viewportWidth >= WIDE_BREAKPOINT;
  }

  private heroHeight(): number {
    if (this.isWide()) {
      return Math.min(MAX_WIDE_HERO_HEIGHT, Math.max(MIN_WIDE_HERO_HEIGHT, this.viewportHeight - WIDE_INSET * 2));
    }
    return Math.min(MAX_COMPACT_HERO_HEIGHT, Math.max(MIN_COMPACT_HERO_HEIGHT, this.viewportWidth * 0.66));
  }

  @Builder
  Artwork() {
    Stack({ alignContent: Alignment.BottomStart }) {
      Image($r('app.media.campus_main')).width(FULL).height(FULL).objectFit(ImageFit.Cover)
        .accessibilityLevel('no')
      Column() {}.width(FULL).height(FULL).linearGradient({
        direction: GradientDirection.Bottom,
        colors: [[0x01081B31, 0.30], [0x3D081B31, 0.60], [0xD9081B31, 1]]
      }).accessibilityLevel('no')
      Row({ space: 12 }) {
        Image($r('app.media.weishi_icon')).width(this.isWide() ? 52 : 40).aspectRatio(1)
          .borderRadius(10).clip(true).accessibilityLevel('no')
        Column({ space: 4 }) {
          Text($r('app.string.EntryAbility_label')).fontSize(this.isWide() ? 40 : 30)
            .fontWeight(FontWeight.Bold).letterSpacing(2).fontColor('#F3F9FF')
          Text($r('app.string.experiment_management_tagline')).fontSize(14).fontColor('#D6E8F4')
        }.alignItems(HorizontalAlign.Start)
      }.width(FULL).padding(this.isWide() ? 36 : 22)
    }.width(this.isWide() ? '54%' : FULL)
      .height(this.heroHeight()).backgroundColor('#0B2037').clip(true)
  }

  build() {
    Scroll() {
      Flex({
        direction: this.isWide() ? FlexDirection.Row : FlexDirection.Column,
        alignItems: ItemAlign.Stretch
      }) {
        this.Artwork()
        Column() {
          Column() {
            this.content()
          }.width(FULL).constraintSize({ maxWidth: FORM_MAX_WIDTH })
        }
        .width(this.isWide() ? '46%' : FULL)
        .constraintSize({ minHeight: this.isWide() ? 0 : Math.max(0, this.viewportHeight - this.heroHeight()) })
        .padding(this.isWide() ? 40 : 24)
        .justifyContent(this.isWide() ? FlexAlign.Center : FlexAlign.Start)
        .foregroundColor($r('app.color.account_ink'))
        .backgroundColor($r('app.color.account_paper'))
      }
      .width(FULL)
      .constraintSize({ maxWidth: this.isWide() ? WIDE_MAX_WIDTH : COMPACT_MAX_WIDTH })
      .borderRadius(this.isWide() ? 24 : 0)
      .clip(true)
    }
    .width(FULL).height(FULL)
    .padding(this.isWide() ? WIDE_INSET : 0)
    .align(this.isWide() ? Alignment.Center : Alignment.Top)
    .scrollBar(BarState.Auto)
    .linearGradient({ angle: 145, colors: [['#EDF5FB', 0], ['#D9E7F3', 1]] })
    .onSizeChange((_previous: SizeOptions, current: SizeOptions) => {
      this.viewportWidth = Number(current.width);
      this.viewportHeight = Number(current.height);
    })
  }
}
