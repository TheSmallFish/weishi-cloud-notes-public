const WIDTH: string = '100%';
const RADIUS: number = 16;
const INSET: number = 16;

@Component
export struct CampusHero {
  @Prop photo: Resource = $r('app.media.campus_minggugong');
  @Prop title: Resource = $r('app.string.EntryAbility_label');
  @Prop subtitle: Resource | null = null;
  @Prop caption: string = '';
  @Prop tileHeight: number = 152;

  build() {
    Stack({ alignContent: Alignment.BottomStart }) {
      Image(this.photo).width(WIDTH).height(WIDTH).objectFit(ImageFit.Cover).accessibilityLevel('no')
      Column() {}.width(WIDTH).height(WIDTH).linearGradient({
        direction: GradientDirection.Bottom,
        colors: [[0x10102846, 0], [0x55102846, 0.45], [0xf0102846, 1]]
      }).accessibilityLevel('no')
      Column({ space: 4 }) {
        Text(this.title).fontSize(26).fontWeight(FontWeight.Bold).fontColor(Color.White)
        if (this.subtitle !== null) {
          Text(this.subtitle).fontSize(13).fontColor(Color.White)
        } else if (this.caption) {
          Text(this.caption).fontSize(13).fontColor(Color.White).maxLines(1).textOverflow({ overflow: TextOverflow.Ellipsis })
        }
      }.width(WIDTH).alignItems(HorizontalAlign.Start).padding(INSET)
    }.width(WIDTH).height(this.tileHeight).clip(true).borderRadius(RADIUS).backgroundColor($r('app.color.account_navy'))
  }
}
