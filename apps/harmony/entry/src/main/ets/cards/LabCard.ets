const storage = new LocalStorage();

@Entry(storage)
@Component
struct LabCard {
  @LocalStorageProp('heading') heading: string = '实验待办';
  @LocalStorageProp('task') task: string = '打开工作台';
  @LocalStorageProp('detail') detail: string = '登录后查看待办';
  @LocalStorageProp('secondary') secondary: string = '课程与实验';
  @LocalStorageProp('updated') updated: string = '唯实云记';
  @LocalStorageProp('target') target: string = 'dashboard';
  @LocalStorageProp('shortcut') shortcut: string = 'dashboard';
  @LocalStorageProp('wide') wide: boolean = false;

  private open(entry: string): void {
    postCardAction(this, {
      action: 'router', abilityName: 'EntryAbility', params: { labEntry: entry }
    });
  }

  build() {
    Column({ space: 6 }) {
      Row({ space: 6 }) {
        Image($r('app.media.weishi_icon')).width(21).height(21).borderRadius(6)
        Text(this.heading).fontSize(13).fontWeight(FontWeight.Medium).fontColor('#23477C')
        Blank()
        if (this.wide) {
          Text('唯实云记').fontSize(12).fontColor('#5B7290')
        }
      }.width('100%').onClick(() => this.open('dashboard'))

      Row({ space: 8 }) {
        Column({ space: 4 }) {
          Text(this.task).fontSize(20).fontWeight(FontWeight.Bold).fontColor('#102F60').maxLines(1)
          Text(this.detail).fontSize(12).fontColor('#396293').maxLines(1)
        }.alignItems(HorizontalAlign.Start).layoutWeight(1).height('100%')
        .justifyContent(FlexAlign.Center).onClick(() => this.open(this.target))

        if (this.wide) {
          Text(this.secondary).fontSize(14).fontWeight(FontWeight.Medium)
            .fontColor('#164CA6').backgroundColor('#DBE9FF').borderRadius(14)
            .height('86%').width('41%').textAlign(TextAlign.Center).onClick(() => this.open(this.shortcut))
        }
      }.layoutWeight(1).width('100%')
      Row() {
        Text(this.updated).fontColor('#576F90').fontSize(11).maxLines(1)
        Blank()
        Text(this.wide ? '进入 ›' : '›').fontColor('#1655B9').fontSize(13).fontWeight(FontWeight.Medium)
      }.width('100%').onClick(() => this.open(this.target))
    }
    .width('100%').height('100%').padding(14)
    .linearGradient({ angle: 140, colors: [['#FFFFFF', 0], ['#EAF3FF', 1]] })
  }
}
