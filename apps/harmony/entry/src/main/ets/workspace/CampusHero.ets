import { LabEmblem } from './LabEmblem';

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
  @Prop wide: boolean = false;

  build() {
    Stack() {
      Image(this.photo).width(WIDTH).height(WIDTH).objectFit(ImageFit.Cover).accessibilityLevel('no')
      Column() {}.width(WIDTH).height(WIDTH).linearGradient({
        direction: GradientDirection.Right,
        colors: [[0xed102846, 0], [0xb5102846, 0.45], [0x38102846, 1]]
      }).accessibilityLevel('no')
      Row({ space: INSET }) {
        Column({ space: 5 }) {
          Text(this.title).fontSize(this.wide ? 36 : 26).fontWeight(FontWeight.Bold).fontColor(Color.White)
          if (this.subtitle !== null) {
            Text(this.subtitle).fontSize(13).fontColor(Color.White)
          } else if (this.caption) {
            Text(this.caption).fontSize(14).fontColor(Color.White).maxLines(1)
              .textOverflow({ overflow: TextOverflow.Ellipsis })
          }
        }.layoutWeight(1).alignItems(HorizontalAlign.Start)
        LabEmblem({ emblemSize: this.wide ? 116 : 76 })
      }.width(WIDTH).padding(this.wide ? INSET * 2 : INSET)
    }.width(WIDTH).height(this.tileHeight).clip(true).borderRadius(RADIUS).backgroundColor($r('app.color.account_navy'))
  }
}
