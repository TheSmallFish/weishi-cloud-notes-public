import { CampusHero } from './CampusHero';
import { ALL_ROLES, Role, roleLabel } from '../accounts/Roles';
import { AdminOverview, readAdminOverview } from '../network/AdminOverviewClient';

const WIDTH: string = '100%';
const SECTION_GAP: number = 16;
const CARD_GAP: number = 10;
const RADIUS: number = 16;
const HERO_INITIAL_HEIGHT: number = 162;
const HERO_MIN_HEIGHT: number = 124;
const HERO_MAX_HEIGHT: number = 248;
const HERO_VIEWPORT_SHARE: number = 0.29;
const WIDE_HERO_WIDTH_SHARE: number = 0.21;
const WIDE_HERO_HEIGHT_SHARE: number = 0.42;
const WIDE_VIEWPORT: number = 680;

@Component
export struct WorkspaceHome {
  @Prop address: string = '';
  @Prop token: string = '';
  @Prop displayName: string = '';
  onOpen: (role: string) => void = () => {};
  onAdditional: () => void = () => {};
  onPendingImport: (id: number) => void = () => {};
  onExpired: () => void = () => {};
  @State private overview: AdminOverview | null = null;
  @State private failed: boolean = false;
  @State private heroHeight: number = HERO_INITIAL_HEIGHT;
  @State private viewportHeight: number = 0;
  @State private wide: boolean = false;

  aboutToAppear(): void {
    this.loadOverview();
  }

  private async loadOverview(): Promise<void> {
    this.failed = false;
    const result = await readAdminOverview(this.address, this.token);
    if (result.error === 'SESSION_EXPIRED') {
      this.onExpired();
    } else if (result.error) {
      this.failed = true;
    } else {
      this.overview = JSON.parse(result.data) as AdminOverview;
    }
  }

  private total(role: Role): string {
    if (this.overview === null) return '—';
    switch (role) {
      case Role.Student: return this.overview.roles.student.toString();
      case Role.Teacher: return this.overview.roles.teacher.toString();
      case Role.Admin: return this.overview.roles.admin.toString();
    }
  }

  private pendingLabel(): Resource {
    if (this.overview === null) {
      return this.failed ? $r('app.string.admin_overview_failed') : $r('app.string.admin_overview_loading');
    }
    return this.overview.pending_imports > 0 ?
      $r('app.string.admin_pending_count', this.overview.pending_imports) : $r('app.string.admin_pending_empty');
  }

  @Builder
  PersonTotal(role: Role) {
    Button({ type: ButtonType.Normal }) {
      Column({ space: 3 }) {
        Text(roleLabel(role)).fontSize(13).fontColor($r('app.color.account_muted'))
        Text(this.total(role)).fontSize(24).fontWeight(FontWeight.Bold).fontColor($r('app.color.account_blue'))
      }.width(WIDTH).alignItems(HorizontalAlign.Start).padding(12)
    }.layoutWeight(1).borderRadius(RADIUS).backgroundColor($r('app.color.account_canvas'))
      .onClick(() => { this.onOpen(role); })
  }

  @Builder
  PeopleOverview() {
    Column({ space: CARD_GAP }) {
      Row({ space: CARD_GAP }) {
        Text($r('app.string.admin_people_overview')).fontSize(17).fontWeight(FontWeight.Bold)
          .fontColor($r('app.color.account_ink')).layoutWeight(1)
        if (this.failed) {
          Button($r('app.string.admin_overview_retry'), { type: ButtonType.Normal })
            .backgroundColor(Color.Transparent).fontColor($r('app.color.account_blue'))
            .onClick(() => { this.loadOverview(); })
        }
      }.width(WIDTH)
      Row({ space: CARD_GAP }) {
        ForEach(ALL_ROLES, (role: Role) => {
          this.PersonTotal(role)
        }, (role: Role) => role)
      }.width(WIDTH)
    }.width(WIDTH).alignItems(HorizontalAlign.Start)
  }

  @Builder
  PendingImports() {
    Row({ space: CARD_GAP }) {
      Column({ space: 4 }) {
        Text($r('app.string.admin_pending_imports')).fontSize(15).fontWeight(FontWeight.Medium)
          .fontColor($r('app.color.account_ink'))
        Text(this.pendingLabel()).fontSize(13).fontColor($r('app.color.account_muted'))
      }.alignItems(HorizontalAlign.Start).layoutWeight(1)
      if (this.overview?.latest_pending_import_id != null) {
        Button($r('app.string.admin_pending_view'), { type: ButtonType.Normal })
          .fontSize(13).fontColor($r('app.color.account_blue')).backgroundColor($r('app.color.account_paper'))
          .borderRadius(CARD_GAP).onClick(() => {
            const id = this.overview?.latest_pending_import_id;
            if (id != null) this.onPendingImport(id);
          })
      }
    }.width(WIDTH).padding(12).borderRadius(RADIUS).backgroundColor($r('app.color.account_canvas'))
  }

  @Builder
  Action(title: Resource, detail: Resource, handler: () => void) {
    Button({ type: ButtonType.Normal }) {
      Row({ space: CARD_GAP }) {
        Column({ space: 4 }) {
          Text(title).fontSize(16).fontWeight(FontWeight.Medium).fontColor($r('app.color.account_ink'))
          Text(detail).fontSize(13).fontColor($r('app.color.account_muted'))
        }.alignItems(HorizontalAlign.Start).layoutWeight(1)
        Text('›').fontSize(24).fontColor($r('app.color.account_blue')).accessibilityLevel('no')
      }.width(WIDTH).padding(12)
    }.width(WIDTH).borderRadius(RADIUS).backgroundColor($r('app.color.account_canvas'))
      .accessibilityText(title).onClick(() => { handler(); })
  }

  @Builder
  ManagementTools() {
    Column({ space: CARD_GAP }) {
      Text($r('app.string.admin_quick_actions')).fontSize(17).fontWeight(FontWeight.Bold)
        .fontColor($r('app.color.account_ink'))
      this.Action($r('app.string.people_open'), $r('app.string.admin_people_detail'), () => { this.onOpen(''); })
      this.Action($r('app.string.workspace_admin_tools'), $r('app.string.admin_import_detail'), this.onAdditional)
    }.width(WIDTH).alignItems(HorizontalAlign.Start)
  }

  build() {
    Scroll() {
      Column({ space: SECTION_GAP }) {
        CampusHero({
          photo: $r('app.media.campus_minggugong'), title: $r('app.string.admin_home_title'),
          caption: this.displayName, tileHeight: this.heroHeight, wide: this.wide
        })
        if (this.wide) {
          Row({ space: SECTION_GAP }) {
            Column({ space: SECTION_GAP }) {
              this.PeopleOverview()
              this.PendingImports()
            }.layoutWeight(1)
            Column() {
              this.ManagementTools()
            }.layoutWeight(1)
          }.width(WIDTH).alignItems(VerticalAlign.Top)
        } else {
          this.PeopleOverview()
          this.PendingImports()
          this.ManagementTools()
        }
      }.width(WIDTH).constraintSize({ minHeight: this.wide ? 0 : this.viewportHeight })
        .justifyContent(this.wide ? FlexAlign.Start : FlexAlign.SpaceBetween)
    }.width(WIDTH).height(WIDTH).align(Alignment.Top).scrollBar(BarState.Auto).onSizeChange((_before: SizeOptions, current: SizeOptions) => {
      this.viewportHeight = Number(current.height);
      const width = Number(current.width);
      this.wide = width >= WIDE_VIEWPORT;
      const bannerHeight = this.wide ? Math.min(width * WIDE_HERO_WIDTH_SHARE, this.viewportHeight * WIDE_HERO_HEIGHT_SHARE)
        : this.viewportHeight * HERO_VIEWPORT_SHARE;
      this.heroHeight = Math.min(HERO_MAX_HEIGHT, Math.max(HERO_MIN_HEIGHT, bannerHeight));
    })
  }
}
