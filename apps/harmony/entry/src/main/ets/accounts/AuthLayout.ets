const FULL: string = '100%';
const WIDE_BREAKPOINT: number = 760;
const SHORT_WIDE_MIN_WIDTH: number = 560;
const SHORT_WIDE_MAX_HEIGHT: number = 550;
const SHORT_INSET: number = 12;
const WIDE_MAX_WIDTH: number = 1180;
const COMPACT_MAX_WIDTH: number = 520;
const WIDE_INSET: number = 32;
const FRAME_INSET: number = 10;
const ART_RADIUS: number = 24;
const FORM_MAX_WIDTH: number = 410;
const MIN_WIDE_HERO_HEIGHT: number = 320;
const MAX_WIDE_HERO_HEIGHT: number = 655;
const MIN_COMPACT_HERO_HEIGHT: number = 210;
const MAX_COMPACT_HERO_HEIGHT: number = 300;
const COMPACT_HERO_HEIGHT_SHARE: number = 0.34;
const COMPACT_HERO_WIDTH_SHARE: number = 0.66;

@Component
export struct AuthLayout {
  @BuilderParam content: () => void;
  @State viewportWidth: number = 0;
  @State viewportHeight: number = 0;

  private isShortWide(): boolean {
    return this.viewportWidth >= SHORT_WIDE_MIN_WIDTH && this.viewportHeight <= SHORT_WIDE_MAX_HEIGHT;
  }

  private isWide(): boolean {
    return this.viewportWidth >= WIDE_BREAKPOINT || this.isShortWide();
  }

  private heroHeight(): number {
    if (this.isWide()) {
      const inset = this.isShortWide() ? SHORT_INSET : WIDE_INSET;
      return Math.min(MAX_WIDE_HERO_HEIGHT, Math.max(MIN_WIDE_HERO_HEIGHT, this.viewportHeight - (inset + FRAME_INSET) * 2));
    }
    return Math.min(MAX_COMPACT_HERO_HEIGHT, Math.max(MIN_COMPACT_HERO_HEIGHT,
      this.viewportWidth * COMPACT_HERO_WIDTH_SHARE, this.viewportHeight * COMPACT_HERO_HEIGHT_SHARE));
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
          .borderRadius(14).clip(true).accessibilityLevel('no')
        Column({ space: 4 }) {
          Text($r('app.string.EntryAbility_label')).fontSize(this.isWide() ? 40 : 30)
            .fontWeight(FontWeight.Bold).letterSpacing(2).fontColor('#F3F9FF')
          Text($r('app.string.experiment_management_tagline')).fontSize(14).fontColor('#D6E8F4')
        }.alignItems(HorizontalAlign.Start)
      }.width(FULL).padding(this.isWide() ? 36 : 22)
    }.width(this.isWide() ? '54%' : FULL)
      .height(this.heroHeight()).backgroundColor('#0B2037')
    .borderRadius({ topLeft: this.isWide() ? ART_RADIUS : 0, topRight: this.isWide() ? ART_RADIUS : 0,
        bottomLeft: ART_RADIUS, bottomRight: ART_RADIUS }).clip(true)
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
        .padding(this.isShortWide() ? 18 : this.isWide() ? 40 : 24)
        .justifyContent(FlexAlign.Center)
        .foregroundColor($r('app.color.account_ink'))
        .backgroundColor($r('app.color.account_paper'))
      }
      .width(FULL)
      .constraintSize({ maxWidth: this.isWide() ? WIDE_MAX_WIDTH : COMPACT_MAX_WIDTH })
      .padding(this.isWide() ? FRAME_INSET : 0)
      .backgroundColor($r('app.color.account_paper'))
    .borderRadius(this.isWide() ? ART_RADIUS + FRAME_INSET : 0)
      .clip(true)
    }
    .width(FULL).height(FULL)
    .padding(this.isShortWide() ? SHORT_INSET : this.isWide() ? WIDE_INSET : 0)
    .align(this.isWide() ? Alignment.Center : Alignment.Top)
    .scrollBar(BarState.Auto)
    .linearGradient({ angle: 145, colors: [['#EDF5FB', 0], ['#D9E7F3', 1]] })
    .onSizeChange((_previous: SizeOptions, current: SizeOptions) => {
      this.viewportWidth = Number(current.width);
      this.viewportHeight = Number(current.height);
    })
  }
}
