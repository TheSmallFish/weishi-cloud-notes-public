import { FeedbackLine } from '../workspace/FeedbackLine';
import { NoticeTimer } from '../workspace/NoticeTimer';
import { PageNavigation } from '../workspace/PageNavigation';
import { ApiResponse } from '../network/ApiClient';
import {
  ManagedPerson, NewPerson, PeopleChange, PeopleClient, PeoplePage, PersonChanges, TemporaryCredential
} from '../network/PeopleClient';
import { ALL_ROLES, Role, roleLabel } from './Roles';

const WIDTH: string = '100%';
const GAP: number = 12;
const FIELD_HEIGHT: number = 44;
const ROW_ACTION_GAP: number = 5;
const ROW_ACTION_TEXT: number = 14;
const FIRST_CURSOR: number = 0;
const PAGE_SIZE: number = 5;
const HISTORY_MAX_HEIGHT: number = 320;
const ROLE_FILTERS: string[] = ['', Role.Student, Role.Teacher, Role.Admin];
const FILTER_VALUES: string[] = ['', 'true', 'false', 'deleted'];
const FILTER_LABELS: Resource[] = [$r('app.string.people_all'), $r('app.string.people_enabled'),
  $r('app.string.people_disabled'), $r('app.string.people_deleted')];

enum PeopleView { List, New, Edit, Reset, Delete, Restore, Credential, History }

function peopleError(code: string): Resource {
  switch (code) {
    case 'PERSONNEL_DUPLICATE': return $r('app.string.people_duplicate');
    case 'PERSONNEL_NOT_FOUND': return $r('app.string.people_not_found');
    case 'ACCOUNT_MANAGEMENT_FORBIDDEN': return $r('app.string.people_forbidden');
    case 'PASSWORD_CHANGE_REQUIRED': return $r('app.string.people_change_required');
    case 'PERSONNEL_DELETED': return $r('app.string.people_deleted_error');
    case 'PERSONNEL_ACTIVE_COURSES': return $r('app.string.people_active_courses');
    case 'OWN_ADMIN_ACCESS': return $r('app.string.people_own_access');
    case 'INVALID_INPUT': return $r('app.string.people_invalid');
    case 'DATABASE_UNAVAILABLE': return $r('app.string.database_unavailable');
    case 'NETWORK_UNAVAILABLE': return $r('app.string.connection_failed');
    default: return $r('app.string.request_failed');
  }
}

function actionText(action: string): Resource {
  switch (action) {
    case 'create': return $r('app.string.people_history_create');
    case 'reset_password': return $r('app.string.people_history_reset');
    case 'delete': return $r('app.string.people_delete');
    case 'restore': return $r('app.string.people_restore');
    default: return $r('app.string.people_history_update');
  }
}

function statusLabel(person: ManagedPerson): Resource {
  if (person.deleted_at) return $r('app.string.people_deleted');
  return person.enabled ? $r('app.string.people_enabled') : $r('app.string.people_disabled');
}

@Component
export struct PeoplePanel {
  @Prop address: string = '';
  @Prop token: string = '';
  @Prop ownLogin: string = '';
  @Prop initialRole: string = '';
  onSessionExpired: () => void = () => {};
  onNavigate: () => void = () => {};
  @State private view: PeopleView = PeopleView.List;
  @State private rows: ManagedPerson[] = [];
  @State private cursors: number[] = [FIRST_CURSOR];
  @State private nextAfter: number | null = null;
  @State private queryText: string = '';
  @State private filterIndex: number = 0;
  @State private selectedRole: string = '';
  @State private name: string = '';
  @State private loginName: string = '';
  @State private chosenRoles: string[] = [];
  @State private accountEnabled: boolean = true;
  @State private reason: string = '';
  @State private subject: ManagedPerson | null = null;
  @State private issued: TemporaryCredential | null = null;
  @State private changes: PeopleChange[] = [];
  @State private historyExhausted: boolean = false;
  @State private error: Resource | null = null;
  @State private notice: Resource | null = null;
  @State private busy: boolean = false;
  private query: string = '';
  private filter: string = '';
  private noticeTimer: NoticeTimer = new NoticeTimer();

  aboutToAppear(): void {
    this.noticeTimer.start();
    this.selectedRole = this.initialRole;
    this.search();
  }

  aboutToDisappear(): void {
    this.noticeTimer.stop();
  }

  private showNotice(message: Resource): void {
    this.notice = message;
    this.noticeTimer.schedule(() => { this.notice = null; });
  }

  private client(): PeopleClient {
    return new PeopleClient(this.address, this.token);
  }

  private accept(result: ApiResponse): boolean {
    if (result.error === 'SESSION_EXPIRED') {
      this.onSessionExpired();
    } else if (result.error) {
      this.error = peopleError(result.error);
    }
    return !result.error;
  }

  private async load(query: string, filter: string, cursors: number[], role: string = this.selectedRole): Promise<void> {
    const result = await this.client().list(query, filter, cursors[cursors.length - 1], role, PAGE_SIZE);
    if (!this.accept(result)) return;
    const page = JSON.parse(result.data) as PeoplePage;
    this.rows = page.accounts;
    this.nextAfter = page.next_after;
    this.cursors = cursors;
    this.query = query;
    this.filter = filter;
    this.selectedRole = role;
  }

  private async loadPage(query: string, filter: string, cursors: number[], role: string = this.selectedRole): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    this.error = null;
    try {
      await this.load(query, filter, cursors, role);
    } finally {
      this.busy = false;
    }
  }

  private search(): void {
    this.loadPage(this.queryText.trim(), FILTER_VALUES[this.filterIndex], [FIRST_CURSOR]);
  }

  private goTo(next: PeopleView): void {
    this.view = next;
    this.error = null;
    this.onNavigate();
  }

  private edit(next: PeopleView, account: ManagedPerson | null): void {
    this.subject = account;
    this.name = account?.display_name ?? '';
    this.loginName = account?.login_name ?? '';
    this.chosenRoles = account?.roles.slice() ?? [];
    this.accountEnabled = account?.enabled ?? true;
    this.reason = '';
    this.notice = null;
    this.goTo(next);
  }

  private toggleRole(role: Role, selected: boolean): void {
    this.chosenRoles = selected ? [...this.chosenRoles, role] : this.chosenRoles.filter((value: string) => value !== role);
  }

  private async save(): Promise<void> {
    if (this.busy) return;
    const mode = this.view;
    const body: PersonChanges = {
      display_name: this.name.trim(), enabled: this.accountEnabled, roles: this.chosenRoles, reason: this.reason.trim()
    };
    const loginName = this.loginName.trim();
    if (!body.reason || (mode !== PeopleView.Reset && !body.display_name) ||
      (mode === PeopleView.New && !loginName)) {
      this.error = $r('app.string.people_invalid');
      return;
    }
    if (mode !== PeopleView.Reset && body.roles.length === 0) {
      this.error = $r('app.string.people_role_required');
      return;
    }
    this.busy = true;
    this.error = null;
    try {
      const client = this.client();
      const person = this.subject;
      let result: ApiResponse;
      if (mode === PeopleView.New) {
        const person: NewPerson = {
          login_name: loginName, display_name: body.display_name,
          enabled: body.enabled, roles: body.roles, reason: body.reason
        };
        result = await client.create(person);
      } else if (person !== null) {
        result = mode === PeopleView.Reset ? await client.reset(person.id, body.reason) :
          await client.update(person.id, body);
      } else {
        return;
      }
      if (!this.accept(result)) return;
      this.showNotice(mode === PeopleView.Reset ? $r('app.string.people_reset_saved') : $r('app.string.people_saved'));
      if (mode === PeopleView.Edit) {
        this.goTo(PeopleView.List);
        await this.load(this.query, this.filter, this.cursors);
      } else {
        this.issued = JSON.parse(result.data) as TemporaryCredential;
        this.goTo(PeopleView.Credential);
      }
    } finally {
      this.busy = false;
    }
  }

  private async saveDeletion(): Promise<void> {
    const person = this.subject;
    if (this.busy || person === null) return;
    const reason = this.reason.trim();
    if (!reason) {
      this.error = $r('app.string.people_reason_required');
      return;
    }
    this.busy = true;
    this.error = null;
    const deleting = this.view === PeopleView.Delete;
    try {
      if (!this.accept(await this.client().changeDeletion(person.id, deleting, reason))) return;
      this.close();
      this.showNotice(deleting ? $r('app.string.people_delete_done') : $r('app.string.people_restore_done'));
      await this.load(this.query, this.filter, [FIRST_CURSOR]);
    } finally {
      this.busy = false;
    }
  }

  private close(): void {
    const refresh = this.view === PeopleView.Credential;
    this.issued = null;
    this.subject = null;
    this.goTo(PeopleView.List);
    if (refresh) this.loadPage(this.query, this.filter, this.cursors);
  }

  private openHistory(account: ManagedPerson): void {
    this.subject = account;
    this.changes = [];
    this.historyExhausted = false;
    this.notice = null;
    this.goTo(PeopleView.History);
    this.loadHistory();
  }

  private async loadHistory(): Promise<void> {
    const account = this.subject;
    if (this.busy || account === null) return;
    this.busy = true;
    this.error = null;
    try {
      const before = this.changes.length ? this.changes[this.changes.length - 1].id : FIRST_CURSOR;
      const result = await this.client().history(account.id, before);
      if (!this.accept(result)) return;
      const entries = JSON.parse(result.data) as PeopleChange[];
      this.changes = [...this.changes, ...entries];
      this.historyExhausted = !entries.length;
    } finally {
      this.busy = false;
    }
  }

  @Builder
  RoleLine(roles: string[]) {
    Row({ space: GAP }) {
      ForEach(roles, (role: string) => {
        Text(roleLabel(role)).fontSize(14)
      }, (role: string) => role)
      if (!roles.length) {
        Text($r('app.string.people_unassigned')).fontSize(14)
      }
    }
  }

  @Builder
  RowAction(label: Resource, handler: () => void, destructive: boolean = false) {
    Button(label, { type: ButtonType.Normal }).enabled(!this.busy)
      .backgroundColor($r('app.color.account_paper'))
      .fontColor(destructive ? $r('app.color.account_error') : $r('app.color.account_blue'))
      .fontSize(ROW_ACTION_TEXT).borderRadius(ROW_ACTION_GAP).margin({ right: ROW_ACTION_GAP })
      .onClick(() => { handler(); })
  }

  @Builder
  PersonRow(person: ManagedPerson) {
    Column({ space: GAP }) {
      Row() {
        Text(person.display_name).fontSize(17).fontWeight(FontWeight.Bold).layoutWeight(1)
        Text(statusLabel(person))
          .fontSize(13).fontColor($r('app.color.account_blue'))
      }.width(WIDTH)
      Text(person.login_name).fontSize(14).fontColor($r('app.color.account_muted'))
      this.RoleLine(person.roles)
      Flex({ wrap: FlexWrap.Wrap }) {
        if (person.deleted_at) {
          this.RowAction($r('app.string.people_restore'), () => { this.edit(PeopleView.Restore, person); })
        } else {
          this.RowAction($r('app.string.people_edit'), () => { this.edit(PeopleView.Edit, person); })
          if (person.login_name !== this.ownLogin) {
            this.RowAction($r('app.string.people_reset'), () => { this.edit(PeopleView.Reset, person); })
            this.RowAction($r('app.string.people_delete'), () => { this.edit(PeopleView.Delete, person); }, true)
          }
        }
        this.RowAction($r('app.string.people_history'), () => { this.openHistory(person); })
      }.width(WIDTH)
    }
    .alignItems(HorizontalAlign.Start).width(WIDTH).padding(GAP)
    .backgroundColor($r('app.color.account_canvas')).borderRadius(GAP)
  }

  @Builder
  PersonList() {
    Row() {
      Text($r('app.string.people_title')).fontSize(24).fontWeight(FontWeight.Bold).layoutWeight(1)
      Button($r('app.string.people_new')).enabled(!this.busy)
        .backgroundColor($r('app.color.account_blue')).onClick(() => { this.edit(PeopleView.New, null); })
    }.width(WIDTH)
    Row({ space: 4 }) {
      ForEach(ROLE_FILTERS, (role: string) => {
        Button(role ? roleLabel(role) : $r('app.string.people_role_all'), { type: ButtonType.Normal })
          .layoutWeight(1).height(FIELD_HEIGHT).padding(0).fontSize(13)
          .fontColor(role === this.selectedRole ? Color.White : $r('app.color.account_blue'))
          .backgroundColor(role === this.selectedRole ? $r('app.color.account_blue') : $r('app.color.account_canvas'))
          .enabled(!this.busy).onClick(() => {
            this.loadPage(this.queryText.trim(), FILTER_VALUES[this.filterIndex], [FIRST_CURSOR], role);
          })
      }, (role: string) => role || 'all')
    }.width(WIDTH)
    TextInput({ text: this.queryText, placeholder: $r('app.string.people_query') })
      .height(FIELD_HEIGHT).enabled(!this.busy).onChange((value: string) => { this.queryText = value; })
      .enterKeyType(EnterKeyType.Search).onSubmit(() => { this.search(); })
    Row({ space: GAP }) {
      Text($r('app.string.people_filter')).fontSize(14)
      Select([{ value: $r('app.string.people_all') }, { value: $r('app.string.people_enabled') },
        { value: $r('app.string.people_disabled') }, { value: $r('app.string.people_deleted') }])
        .selected(this.filterIndex).value(FILTER_LABELS[this.filterIndex]).enabled(!this.busy).onSelect((index: number) => { this.filterIndex = index; })
      Blank()
      Button($r('app.string.people_search')).enabled(!this.busy).onClick(() => { this.search(); })
    }.width(WIDTH)
    if (!this.busy && this.error === null && !this.rows.length) {
      Text($r('app.string.people_empty')).fontSize(14)
    }
    if (this.cursors.length > 1 || this.nextAfter !== null) {
      PageNavigation({
        page: this.cursors.length, hasNext: this.nextAfter !== null, busy: this.busy,
        onPrevious: () => { this.loadPage(this.query, this.filter, this.cursors.slice(0, -1)); },
        onNext: () => {
          if (this.nextAfter !== null) this.loadPage(this.query, this.filter, [...this.cursors, this.nextAfter]);
        }
      })
    }
    ForEach(this.rows, (person: ManagedPerson) => {
      this.PersonRow(person)
    }, (person: ManagedPerson) => JSON.stringify(person))
  }

  @Builder
  DeletionForm(deleting: boolean) {
    Text(deleting ? $r('app.string.people_delete') : $r('app.string.people_restore'))
      .fontSize(23).fontWeight(FontWeight.Bold)
    Text(this.subject?.login_name ?? '').fontSize(15)
    Text(deleting ? $r('app.string.people_delete_hint') : $r('app.string.people_restore_hint')).fontSize(14)
    Text($r('app.string.people_reason')).fontSize(14)
    TextArea({ text: this.reason }).enabled(!this.busy).onChange((value: string) => { this.reason = value; })
    Row({ space: GAP }) {
      Button(deleting ? $r('app.string.people_delete_confirm') : $r('app.string.people_restore_confirm'))
        .enabled(!this.busy).backgroundColor(deleting ? $r('app.color.account_error') : $r('app.color.account_blue'))
        .onClick(() => { this.saveDeletion(); })
      Button($r('app.string.cancel')).enabled(!this.busy).onClick(() => { this.close(); })
    }
  }

  @Builder
  PersonForm() {
    Text(this.view === PeopleView.New ? $r('app.string.people_new') :
      this.view === PeopleView.Edit ? $r('app.string.people_edit') : $r('app.string.people_reset'))
      .fontSize(23).fontWeight(FontWeight.Bold)
    if (this.view === PeopleView.New) {
      Text($r('app.string.profile_account_label')).fontSize(14)
      TextInput({ text: this.loginName }).height(FIELD_HEIGHT).enabled(!this.busy)
        .onChange((value: string) => { this.loginName = value; })
    } else {
      Text(this.subject?.login_name ?? '').fontSize(15)
    }
    if (this.view !== PeopleView.Reset) {
      Text($r('app.string.people_name')).fontSize(14)
      TextInput({ text: this.name }).height(FIELD_HEIGHT).enabled(!this.busy)
        .onChange((value: string) => { this.name = value; })
      Text($r('app.string.people_roles')).fontSize(14)
      Flex({ wrap: FlexWrap.Wrap }) {
        ForEach(ALL_ROLES, (role: Role) => {
          Row() {
            Checkbox({ name: role }).select(this.chosenRoles.includes(role))
              .enabled(!this.busy && !(role === Role.Admin && this.subject?.login_name === this.ownLogin))
              .onChange((selected: boolean) => { this.toggleRole(role, selected); })
            Text(roleLabel(role)).fontSize(14)
          }.margin({ right: GAP })
        }, (role: Role) => role)
      }.width(WIDTH)
      Row({ space: GAP }) {
        Text($r('app.string.people_filter')).fontSize(14)
        Select([{ value: $r('app.string.people_enabled') }, { value: $r('app.string.people_disabled') }])
          .selected(this.accountEnabled ? 0 : 1)
          .value(this.accountEnabled ? $r('app.string.people_enabled') : $r('app.string.people_disabled'))
          .enabled(!this.busy && this.subject?.login_name !== this.ownLogin)
          .onSelect((index: number) => { this.accountEnabled = index === 0; })
      }
    } else {
      Text($r('app.string.people_reset_hint')).fontSize(14)
    }
    Text(this.view === PeopleView.Reset ? $r('app.string.people_reset_reason') : $r('app.string.people_reason')).fontSize(14)
    TextArea({ text: this.reason }).enabled(!this.busy)
      .onChange((value: string) => { this.reason = value; })
    Row({ space: GAP }) {
      Button(this.view === PeopleView.Reset ? $r('app.string.people_generate') : $r('app.string.people_save'))
        .enabled(!this.busy).backgroundColor($r('app.color.account_blue')).onClick(() => { this.save(); })
      Button($r('app.string.cancel')).enabled(!this.busy).onClick(() => { this.close(); })
    }
  }

  @Builder
  ChangeState(value: ManagedPerson) {
    Column({ space: GAP }) {
      Text(value.display_name).fontSize(14)
      this.RoleLine(value.roles)
      Text(statusLabel(value)).fontSize(14)
    }.alignItems(HorizontalAlign.Start).layoutWeight(1)
  }

  @Builder
  History() {
    Text($r('app.string.people_history')).fontSize(23).fontWeight(FontWeight.Bold)
    Text(this.subject?.display_name ?? '').fontSize(15)
    if (!this.busy && this.error === null && !this.changes.length) {
      Text($r('app.string.people_history_empty')).fontSize(14)
    }
    Scroll() {
      Column({ space: GAP }) {
        ForEach(this.changes, (entry: PeopleChange) => {
          Column({ space: GAP }) {
            Text(actionText(entry.action)).fontSize(16).fontWeight(FontWeight.Bold)
            Text(entry.actor_login + ' · ' + new Date(entry.occurred_at).toLocaleString()).fontSize(13)
            if (entry.action !== 'reset_password') {
              Row({ space: GAP }) {
                if (entry.before !== null) {
                  this.ChangeState(entry.before)
                  Text('→')
                }
                this.ChangeState(entry.after)
              }.width(WIDTH)
            }
            Text(entry.reason).fontSize(14)
          }.width(WIDTH).alignItems(HorizontalAlign.Start).padding(GAP)
            .backgroundColor($r('app.color.account_canvas')).borderRadius(GAP)
        }, (entry: PeopleChange) => entry.id.toString())
      }.width(WIDTH)
    }.width(WIDTH).constraintSize({ maxHeight: HISTORY_MAX_HEIGHT }).scrollBar(BarState.Auto)
    Row({ space: GAP }) {
      if (this.changes.length && !this.historyExhausted) {
        Button($r('app.string.people_history_more')).enabled(!this.busy).onClick(() => { this.loadHistory(); })
      }
      Button($r('app.string.people_close')).enabled(!this.busy).onClick(() => { this.close(); })
    }
  }

  build() {
    Column({ space: GAP }) {
      if (this.view === PeopleView.List) {
        this.PersonList()
      } else if (this.view === PeopleView.Credential) {
        Text($r('app.string.people_password')).fontSize(23).fontWeight(FontWeight.Bold)
        Text(this.issued?.account.login_name ?? '').fontSize(15)
        Text(this.issued?.initial_password ?? '').fontSize(18).copyOption(CopyOptions.LocalDevice).width(WIDTH)
          .padding(GAP).backgroundColor($r('app.color.account_canvas')).borderRadius(GAP)
        Text(this.issued?.account.must_change_password ? $r('app.string.people_password_hint') :
          $r('app.string.people_password_optional')).fontSize(14)
        Button($r('app.string.people_close')).enabled(!this.busy).onClick(() => { this.close(); })
      } else if (this.view === PeopleView.History) {
        this.History()
      } else if (this.view === PeopleView.Delete || this.view === PeopleView.Restore) {
        this.DeletionForm(this.view === PeopleView.Delete)
      } else {
        this.PersonForm()
      }
      if (this.notice !== null) {
        FeedbackLine({ message: this.notice, onDismiss: () => { this.noticeTimer.clear(); this.notice = null; } })
      }
      if (this.busy) {
        Text($r('app.string.people_busy')).fontSize(14)
      }
      if (this.error !== null) {
        FeedbackLine({ message: this.error, error: true, onDismiss: () => { this.error = null; } })
      }
    }.width(WIDTH).alignItems(HorizontalAlign.Start)
  }
}
