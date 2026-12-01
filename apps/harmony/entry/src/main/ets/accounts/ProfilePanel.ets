import { pasteboard } from '@kit.BasicServicesKit';
import { AccountView, savePhone } from '../network/AuthClient';
import { FeedbackLine } from '../workspace/FeedbackLine';
import { NoticeTimer } from '../workspace/NoticeTimer';
import { roleLabel } from './Roles';

const WIDTH: string = '100%';
const SPACING: number = 10;
const RADIUS: number = 12;
const PHONE_INPUT_LIMIT: number = 32;
const TWO_COLUMN_MIN_WIDTH: number = 680;
const WIDE_CARD_WIDTH: string = '49%';
const CARD_INSET: number = 16;
const AVATAR_SIZE: number = 54;

@Component
export struct ProfilePanel {
  @Prop account: AccountView | null = null;
  @Prop role: string = '';
  @Prop apiOrigin: string = '';
  @Prop token: string = '';
  @State wide: boolean = false;
  @State editing: boolean = false;
  @State phone: string = '';
  @State help: boolean = false;
  @State busy: boolean = false;
  @State notice: Resource | null = null;
  @State error: boolean = false;
  onUpdate: (account: AccountView) => void = () => {};
  onExpired: () => void = () => {};
  onPassword: () => void = () => {};
  onSwitch: () => void = () => {};
  onLogout: () => void = () => {};

  private noticeTimer: NoticeTimer = new NoticeTimer();

  aboutToAppear(): void {
    this.noticeTimer.start();
  }

  aboutToDisappear(): void {
    this.noticeTimer.stop();
  }

  private copyAccount(): void {
    this.noticeTimer.clear();
    this.error = false;
    try {
      pasteboard.getSystemPasteboard().setDataSync(pasteboard.createData(pasteboard.MIMETYPE_TEXT_PLAIN, this.account?.login_name ?? ''));
      this.notice = $r('app.string.profile_copy_done');
      this.noticeTimer.schedule(() => { this.notice = null; });
    } catch {
      this.error = true;
      this.notice = $r('app.string.profile_copy_failed');
    }
  }

  private editPhone(): void {
    this.noticeTimer.clear();
    this.notice = null;
    this.phone = this.account?.phone_number ?? '';
    this.editing = true;
  }

  private async submitPhone(): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    this.noticeTimer.clear();
    this.notice = null;
    try {
      const result = await savePhone(this.apiOrigin, this.token, this.phone);
      const account = result.account;
      if (account !== null && !result.error) {
        this.onUpdate(account);
        this.editing = false;
        this.error = false;
        this.notice = $r('app.string.profile_phone_saved');
        this.noticeTimer.schedule(() => { this.notice = null; });
      } else if (result.error === 'SESSION_EXPIRED') {
        this.onExpired();
      } else {
        this.error = true;
        this.notice = result.error === 'INVALID_INPUT' ? $r('app.string.profile_phone_invalid') :
          $r('app.string.request_failed');
      }
    } finally {
      this.busy = false;
    }
  }

  @Builder
  RowAction(label: Resource, handler: () => void, destructive: boolean = false) {
    Button({ type: ButtonType.Normal }) {
      Row() {
        Text(label).fontSize(15)
          .fontColor(destructive ? $r('app.color.account_error') : $r('app.color.account_ink')).layoutWeight(1)
        Text('›').fontSize(22).fontColor($r('app.color.account_blue'))
      }.width(WIDTH)
    }.width(WIDTH).height(44).enabled(!this.busy).padding({ left: 10, right: 10 })
      .backgroundColor(Color.Transparent).accessibilityText(label).onClick(() => { handler(); })
  }

  @Builder
  Identity() {
    Row({ space: CARD_INSET }) {
      Text((this.account?.display_name ?? '').slice(0, 1))
        .width(AVATAR_SIZE).height(AVATAR_SIZE).textAlign(TextAlign.Center)
        .fontSize(25).fontWeight(FontWeight.Bold).fontColor(Color.White)
        .backgroundColor($r('app.color.account_navy')).borderRadius(RADIUS).accessibilityLevel('no')
      Column({ space: 4 }) {
        Text(this.account?.display_name ?? '').fontSize(this.wide ? 29 : 23).fontWeight(FontWeight.Bold)
          .fontColor($r('app.color.account_navy'))
        Text(roleLabel(this.role)).fontSize(14).fontColor($r('app.color.account_blue'))
      }.alignItems(HorizontalAlign.Start).layoutWeight(1)
      if ((this.account?.roles.length ?? 0) > 1) {
        Button($r('app.string.change_role'), { type: ButtonType.Normal })
          .fontColor($r('app.color.account_blue')).backgroundColor($r('app.color.account_paper'))
          .borderRadius(RADIUS).enabled(!this.busy).onClick(() => { this.onSwitch(); })
      }
    }.width(WIDTH).padding(this.wide ? CARD_INSET * 2 : CARD_INSET)
      .linearGradient({ angle: 115, colors: [['#E4EFFF', 0], ['#F9FBFF', 1]] })
      .border({ width: 1, color: $r('app.color.account_line') }).borderRadius(RADIUS)
  }

  @Builder
  PersonalInfo() {
    Column({ space: SPACING }) {
      Text($r('app.string.profile_personal_info')).fontSize(17).fontWeight(FontWeight.Bold)
        .fontColor($r('app.color.account_navy'))
      Row({ space: SPACING }) {
        Column({ space: 3 }) {
          Text($r('app.string.profile_account_label')).fontSize(13).fontColor($r('app.color.account_muted'))
          Text(this.account?.login_name ?? '').fontSize(16).fontWeight(FontWeight.Medium)
        }.alignItems(HorizontalAlign.Start).layoutWeight(1)
        Button($r('app.string.profile_copy'), { type: ButtonType.Normal })
          .backgroundColor($r('app.color.account_canvas')).fontColor($r('app.color.account_blue'))
          .borderRadius(RADIUS).onClick(() => { this.copyAccount(); })
      }.width(WIDTH)
      Divider().color($r('app.color.account_line'))
      Row({ space: SPACING }) {
        Column({ space: 3 }) {
          Text($r('app.string.profile_phone')).fontSize(13).fontColor($r('app.color.account_muted'))
          Text(this.account?.phone_number || $r('app.string.profile_phone_empty')).fontSize(16)
        }.alignItems(HorizontalAlign.Start).layoutWeight(1)
        Button(this.account?.phone_number ? $r('app.string.people_edit') : $r('app.string.profile_phone_add'),
          { type: ButtonType.Normal })
          .backgroundColor($r('app.color.account_canvas')).fontColor($r('app.color.account_blue'))
          .borderRadius(RADIUS).enabled(!this.busy).onClick(() => { this.editPhone(); })
      }.width(WIDTH)
      if (this.editing) {
        TextInput({ text: this.phone, placeholder: $r('app.string.profile_phone') })
          .type(InputType.PhoneNumber).maxLength(PHONE_INPUT_LIMIT).enabled(!this.busy)
          .onChange((value: string) => { this.phone = value; })
        Row({ space: SPACING }) {
          Button($r('app.string.profile_phone_save')).enabled(!this.busy).onClick(() => { this.submitPhone(); })
          Button($r('app.string.cancel')).enabled(!this.busy)
            .onClick(() => { this.editing = false; this.notice = null; })
        }
      }
    }.width(this.wide ? WIDE_CARD_WIDTH : WIDTH).padding(CARD_INSET)
      .margin({ bottom: this.wide ? 0 : SPACING }).alignItems(HorizontalAlign.Start)
      .backgroundColor($r('app.color.account_paper'))
      .border({ width: 1, color: $r('app.color.account_line') }).borderRadius(RADIUS)
  }

  @Builder
  AccountSecurity() {
    Column() {
      Text($r('app.string.profile_security')).fontSize(17).fontWeight(FontWeight.Bold)
        .fontColor($r('app.color.account_navy')).padding({ bottom: SPACING })
      this.RowAction($r('app.string.edit_password'), this.onPassword)
      Divider().color($r('app.color.account_line'))
      this.RowAction($r('app.string.profile_help'), () => { this.help = !this.help; })
      if (this.help) {
        Text($r('app.string.profile_help_detail')).fontSize(13).fontColor($r('app.color.account_muted')).padding(SPACING)
        Text($r('app.string.campus_photo_license')).fontSize(12).fontColor($r('app.color.account_muted')).padding(SPACING)
      }
      Divider().color($r('app.color.account_line'))
      this.RowAction($r('app.string.logout'), this.onLogout, true)
    }.width(this.wide ? WIDE_CARD_WIDTH : WIDTH).padding(CARD_INSET).alignItems(HorizontalAlign.Start)
      .backgroundColor($r('app.color.account_paper'))
      .border({ width: 1, color: $r('app.color.account_line') }).borderRadius(RADIUS)
  }

  build() {
    Column({ space: CARD_INSET }) {
      Text($r('app.string.my_account')).fontSize(24).fontWeight(FontWeight.Bold)
        .fontColor($r('app.color.account_navy'))
      this.Identity()
      Flex({
        direction: this.wide ? FlexDirection.Row : FlexDirection.Column,
        justifyContent: this.wide ? FlexAlign.SpaceBetween : FlexAlign.Start,
        alignItems: ItemAlign.Start
      }) {
        this.PersonalInfo()
        this.AccountSecurity()
      }.width(WIDTH)
      if (this.notice !== null) {
        FeedbackLine({
          message: this.notice, error: this.error,
          onDismiss: () => { this.noticeTimer.clear(); this.notice = null; }
        })
      }
    }.width(WIDTH).alignItems(HorizontalAlign.Start).onSizeChange((_previous: SizeOptions, current: SizeOptions) => {
      this.wide = Number(current.width) >= TWO_COLUMN_MIN_WIDTH;
    })
  }
}
