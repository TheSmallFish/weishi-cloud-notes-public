const RADIUS: number = 14;
const EMBLEM_COLOR: ResourceColor = '#D9EFFF';
const FLASK_VIEWPORT: string = '24px';
const FLASK_STROKE: string = '1.25px';
const FLASK_OUTLINE: string = 'M8 2 H16 M10 2 V8 L4.5 18 A2 2 0 0 0 6.25 21 H17.75 A2 2 0 0 0 19.5 18 L14 8 V2 M7 15 H17';

@Component
export struct LabEmblem {
  @Prop emblemSize: number = 76;

  build() {
    Stack() {
      Row() {}
        .width(this.emblemSize * 0.78).aspectRatio(1).borderRadius(this.emblemSize)
        .border({ width: 0.7, color: EMBLEM_COLOR, style: BorderStyle.Dashed })
      Row() {}
        .width(this.emblemSize * 0.62).aspectRatio(1).borderRadius(this.emblemSize)
        .border({ width: 1, color: EMBLEM_COLOR })
      Shape() {
        Path().commands(FLASK_OUTLINE)
      }.width(this.emblemSize * 0.36).height(this.emblemSize * 0.36)
        .viewPort({ width: FLASK_VIEWPORT, height: FLASK_VIEWPORT })
        .stroke(EMBLEM_COLOR).strokeWidth(FLASK_STROKE).strokeLineCap(LineCapStyle.Round).fill(Color.Transparent)
    }.width(this.emblemSize).height(this.emblemSize).backgroundColor(0xad112e53).borderRadius(RADIUS)
      .accessibilityLevel('no')
  }
}
