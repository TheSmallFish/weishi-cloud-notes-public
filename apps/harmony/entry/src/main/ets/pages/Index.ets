/*
 * Copyright (c) 2026 Huawei Device Co., Ltd.
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

import { PeoplePanel } from '../accounts/PeoplePanel';
import { CoursePanel } from '../courses/CoursePanel';
import { ProfilePanel } from '../accounts/ProfilePanel';
import { WorkspaceHome } from '../workspace/WorkspaceHome';
import { LaunchScreen } from '../workspace/LaunchScreen';
import { CampusHero } from '../workspace/CampusHero';
import { FeedbackLine } from '../workspace/FeedbackLine';
import { WorkspaceWeb } from '../workspace/WorkspaceWeb';
import { Role, roleLabel } from '../accounts/Roles';
import { AccountView, AuthResult, changePassword, signIn, signOut } from '../network/AuthClient';

const STARTUP_MS: number = 2000;
const FULL_WIDTH: string = '100%';
const AUTH_CARD_WIDTH: number = 432;
const LOGIN_PHOTO_HEIGHT: number = 152;
const BRAND_MARK_WIDTH: number = 4;
const BRAND_MARK_HEIGHT: number = 20;
const BRAND_GAP: number = 16;
const CONTENT_MAX_WIDTH: number = 1050;
const PANEL_PADDING: number = 26;
const PANEL_RADIUS: number = 16;
const FORM_SPACING: number = 12;
const FIELD_HEIGHT: number = 46;

enum WorkspacePage { Home, Feature, Profile }

const NAV_HEIGHT: number = 46;

enum AccountStep {
  Login,
  Password,
  Roles,
  Workspace
}

function errorMessage(result: AuthResult): Resource {
  switch (result.error) {
    case 'INVALID_CREDENTIALS': return $r('app.string.login_invalid');
    case 'INVALID_ADDRESS': return $r('app.string.login_service_unavailable');
    case 'ACCOUNT_DISABLED': return $r('app.string.account_disabled');
    case 'SESSION_EXPIRED': return $r('app.string.session_expired');
    case 'PASSWORD_TOO_SHORT': return $r('app.string.password_too_short', result.minLength);
    case 'PASSWORD_UNCHANGED': return $r('app.string.password_unchanged');
    case 'DATABASE_UNAVAILABLE': return $r('app.string.database_unavailable');
    case 'NETWORK_UNAVAILABLE': return $r('app.string.connection_failed');
    default: return $r('app.string.request_failed');
  }
}

@Entry
@Component
struct Index {
  @State launching: boolean = true;
  @State screen: AccountStep = AccountStep.Login;
  @StorageProp('weishiApiOrigin') apiOrigin: string = '';
  @State loginName: string = '';
  @State password: string = '';
  @State current: string = '';
  @State next: string = '';
  @State repeated: string = '';
  @State account: AccountView | null = null;
  @State role: string = '';
  @State busy: boolean = false;
  @State help: boolean = false;
  @State error: Resource | null = null;
  @State workspace: WorkspacePage = WorkspacePage.Home;
  @State workspaceQuery: string = '';
  @State initialPeopleRole: string = '';
  private token: string = '';
  private pageScroller: Scroller = new Scroller();

  private startupTimer: number = -1;

  aboutToAppear(): void {
    if (!this.launching) return;
    this.startupTimer = setTimeout(() => {
      this.launching = false;
      this.startupTimer = -1;
    }, STARTUP_MS);
  }

  aboutToDisappear(): void {
    if (this.startupTimer >= 0) clearTimeout(this.startupTimer);
    this.startupTimer = -1;
  }

  private show(screen: AccountStep): void {
    this.password = '';
    this.current = '';
    this.next = '';
    this.repeated = '';
    this.help = false;
    this.error = null;
    this.screen = screen;
  }

  private resetSession(): void {
    this.account = null;
    this.workspaceQuery = '';
    this.token = '';
    this.role = '';
    this.workspace = WorkspacePage.Home;
    this.show(AccountStep.Login);
  }

  private applySession(result: AuthResult): void {
    const account = result.account;
    if (result.error !== '' || account === null) {
      this.handleError(result);
      return;
    }
    this.account = account;
    this.token = result.token;
    if (account.must_change_password) {
      this.show(AccountStep.Password);
    } else if (account.roles.length === 1) {
      this.role = account.roles[0];
      this.show(AccountStep.Workspace);
    } else if (account.roles.includes(this.role)) {
      this.show(AccountStep.Workspace);
    } else {
      this.show(AccountStep.Roles);
    }
  }

  private handleError(result: AuthResult): void {
    if (result.error === 'SESSION_EXPIRED') {
      this.resetSession();
    }
    if (this.screen === AccountStep.Password && result.error === 'INVALID_CREDENTIALS') {
      this.error = $r('app.string.current_invalid');
    } else {
      this.error = errorMessage(result);
    }
  }

  private async login(): Promise<void> {
    if (this.busy) return;
    const loginName = this.loginName.trim();
    if (!loginName || !this.password) {
      this.error = $r('app.string.login_required');
      return;
    }
    this.busy = true;
    this.error = null;
    try {
      this.applySession(await signIn(this.apiOrigin, loginName, this.password));
    } finally {
      this.busy = false;
    }
  }

  private async updatePassword(): Promise<void> {
    if (this.busy) return;
    if (!this.next || this.next !== this.repeated) {
      this.error = $r('app.string.password_mismatch');
      return;
    }
    if (!this.account?.must_change_password && !this.current) {
      this.error = $r('app.string.current_required');
      return;
    }
    this.busy = true;
    this.error = null;
    try {
      this.applySession(await changePassword(this.apiOrigin, this.token, this.current, this.next));
    } finally {
      this.busy = false;
    }
  }

  private async logout(): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    this.error = null;
    try {
      const outcome = await signOut(this.apiOrigin, this.token);
      if (outcome.error) {
        this.handleError(outcome);
      } else {
        this.resetSession();
      }
    } finally {
      this.busy = false;
    }
  }

  private openWorkspace(query: string): void {
    this.workspaceQuery = 'embedded=1&role=' + encodeURIComponent(this.role) + '&' + query;
  }

  onBackPress(): boolean {
    if (this.workspaceQuery) {
      this.workspaceQuery = '';
      return true;
    }
    if (this.screen === AccountStep.Workspace && this.role === Role.Admin && this.workspace === WorkspacePage.Feature) {
      this.showWorkspace(WorkspacePage.Home);
      return true;
    }
    return false;
  }

  @Builder
  AuthBrand() {
    Row({ space: FORM_SPACING }) {
      Blank()
        .width(BRAND_MARK_WIDTH).height(BRAND_MARK_HEIGHT)
        .backgroundColor($r('app.color.account_blue')).borderRadius(BRAND_MARK_WIDTH)
      Text($r('app.string.EntryAbility_label')).fontSize(23).fontWeight(FontWeight.Bold)
        .fontColor($r('app.color.account_navy'))
    }
    .width(FULL_WIDTH)
    .margin({ bottom: BRAND_GAP })
  }

  @Builder
  LoginFields() {
    Column({ space: FORM_SPACING }) {
      Text($r('app.string.account_login')).fontSize(26).fontWeight(FontWeight.Bold)
        .margin({ bottom: FORM_SPACING })
      Text($r('app.string.login_name')).fontSize(14)
      TextInput({ text: this.loginName, placeholder: $r('app.string.login_placeholder') })
        .height(FIELD_HEIGHT).enabled(!this.busy).onChange((value: string) => { this.loginName = value; })
      Row() {
        Text($r('app.string.account_password')).fontSize(14)
        Blank()
        Button($r('app.string.password_help'), { type: ButtonType.Normal })
          .height(FIELD_HEIGHT).backgroundColor(Color.Transparent).fontColor($r('app.color.account_blue'))
          .onClick(() => { this.help = !this.help; })
      }
      .width(FULL_WIDTH)
      TextInput({ text: this.password })
        .height(FIELD_HEIGHT).type(InputType.Password).enabled(!this.busy)
        .enterKeyType(EnterKeyType.Go).onSubmit(() => { this.login(); })
        .onChange((value: string) => { this.password = value; })
      if (this.help) {
        Text($r('app.string.password_help_detail')).fontSize(14).fontColor($r('app.color.account_muted'))
      }
      Button(this.busy ? $r('app.string.login_loading') : $r('app.string.account_login'))
        .width(FULL_WIDTH).height(FIELD_HEIGHT).enabled(!this.busy)
        .margin({ top: FORM_SPACING })
        .backgroundColor($r('app.color.account_blue')).onClick(() => { this.login(); })
    }
    .width(FULL_WIDTH)
    .alignItems(HorizontalAlign.Start)
  }

  @Builder
  PasswordFields() {
    Column({ space: FORM_SPACING }) {
      Text(this.account?.must_change_password ? $r('app.string.first_password') : $r('app.string.edit_password'))
        .fontSize(25).fontWeight(FontWeight.Bold)
      if (!this.account?.must_change_password) {
        Text($r('app.string.current_password')).fontSize(14)
        TextInput({ text: this.current, placeholder: $r('app.string.current_password') })
          .height(FIELD_HEIGHT).type(InputType.Password).enabled(!this.busy)
          .onChange((value: string) => { this.current = value; })
      }
      Text($r('app.string.new_password')).fontSize(14)
      TextInput({ text: this.next, placeholder: $r('app.string.new_password') })
        .height(FIELD_HEIGHT).type(InputType.Password).enabled(!this.busy)
        .onChange((value: string) => { this.next = value; })
      Text($r('app.string.confirm_password')).fontSize(14)
      TextInput({ text: this.repeated, placeholder: $r('app.string.confirm_password') })
        .height(FIELD_HEIGHT).type(InputType.Password).enabled(!this.busy)
        .onChange((value: string) => { this.repeated = value; })
      Button(this.busy ? $r('app.string.saving_password') : $r('app.string.save_password'))
        .width(FULL_WIDTH).height(FIELD_HEIGHT).backgroundColor($r('app.color.account_blue'))
        .enabled(!this.busy).onClick(() => { this.updatePassword(); })
      if (this.account?.must_change_password) {
        this.ReturnToLogin()
      } else {
        Button($r('app.string.cancel')).enabled(!this.busy)
          .onClick(() => { this.show(AccountStep.Workspace); })
      }
    }
    .width(FULL_WIDTH)
    .alignItems(HorizontalAlign.Start)
  }

  @Builder
  ReturnToLogin() {
    Button($r('app.string.return_to_login'), { type: ButtonType.Normal })
      .backgroundColor(Color.Transparent).fontColor($r('app.color.account_blue'))
      .enabled(!this.busy).onClick(() => { this.logout(); })
  }

  @Builder
  RoleChoices() {
    Column({ space: FORM_SPACING }) {
      Text($r('app.string.choose_role')).fontSize(26).fontWeight(FontWeight.Bold)
      ForEach(this.account?.roles ?? [], (role: string) => {
        Button(roleLabel(role), { type: ButtonType.Normal }).width(FULL_WIDTH).height(FIELD_HEIGHT)
          .backgroundColor($r('app.color.account_blue')).onClick(() => {
            this.role = role;
            this.workspace = WorkspacePage.Home;
            this.show(AccountStep.Workspace);
          })
      }, (role: string) => role)
      if ((this.account?.roles.length ?? 0) === 0) {
        Text($r('app.string.no_role'))
      }
      this.ReturnToLogin()
    }
    .width(FULL_WIDTH)
    .alignItems(HorizontalAlign.Start)
  }

  @Builder
  AccountPanel() {
    Column({ space: FORM_SPACING }) {
      if (this.screen === AccountStep.Login) {
        CampusHero({
          photo: $r('app.media.campus_entrance'), title: $r('app.string.EntryAbility_label'),
          subtitle: $r('app.string.experiment_management_tagline'), tileHeight: LOGIN_PHOTO_HEIGHT
        })
        this.LoginFields()
      } else {
        this.AuthBrand()
        if (this.screen === AccountStep.Password) this.PasswordFields()
        else this.RoleChoices()
      }
      this.ErrorLine()
    }
    .justifyContent(FlexAlign.Center)
    .width(FULL_WIDTH)
    .padding(PANEL_PADDING)
  }

  @Builder
  ErrorLine() {
    if (this.error !== null) {
      FeedbackLine({ message: this.error, error: true, onDismiss: () => { this.error = null; } })
    }
  }

  @Builder
  WorkspacePanel() {
    Column({ space: FORM_SPACING }) {
      Row() {
        Text($r('app.string.EntryAbility_label')).fontSize(20).fontWeight(FontWeight.Bold)

      }
      .width(FULL_WIDTH)
      if (this.workspace === WorkspacePage.Profile) {
        ProfilePanel({
          account: this.account, role: this.role, apiOrigin: this.apiOrigin, token: this.token,
          onUpdate: (account: AccountView) => { this.account = account; },
          onExpired: () => { this.workspaceExpired(); },
          onPassword: () => { this.show(AccountStep.Password); },
          onSwitch: () => { this.role = ''; this.show(AccountStep.Roles); },
          onLogout: () => { this.logout(); }
        })
      } else if (this.role === Role.Admin) {
        Button($r('app.string.people_back'), { type: ButtonType.Normal })
          .backgroundColor(Color.Transparent).fontColor($r('app.color.account_blue'))
          .onClick(() => { this.showWorkspace(WorkspacePage.Home); })
        PeoplePanel({
          address: this.apiOrigin, token: this.token, ownLogin: this.account?.login_name ?? '',
          initialRole: this.initialPeopleRole,
          onSessionExpired: () => { this.workspaceExpired(); },
          onNavigate: () => { this.pageScroller.scrollEdge(Edge.Top); }
        })
      } else {
        CoursePanel({
          address: this.apiOrigin, token: this.token, role: this.role,
          onOpenCourse: (courseId: number) => { this.openWorkspace('course=' + courseId); },
          onSessionExpired: () => { this.workspaceExpired(); },
          onNavigate: () => { this.pageScroller.scrollEdge(Edge.Top); }
        })
      }
      this.ErrorLine()
    }
    .width(FULL_WIDTH)
    .padding(PANEL_PADDING)
    .alignItems(HorizontalAlign.Start)
  }

  private showWorkspace(page: WorkspacePage): void {
    this.workspace = page;
    this.pageScroller.scrollEdge(Edge.Top);
  }

  private workspaceExpired(): void {
    this.resetSession();
    this.error = $r('app.string.session_expired');
  }

  private isCurrentPage(page: WorkspacePage): boolean {
    return this.workspace === page || (this.role === Role.Admin && page === WorkspacePage.Home &&
      this.workspace === WorkspacePage.Feature);
  }

  @Builder
  NavigationButton(label: Resource, page: WorkspacePage) {
    Button(label, { type: ButtonType.Normal }).layoutWeight(1).height(NAV_HEIGHT).borderRadius(FORM_SPACING)
      .backgroundColor(this.isCurrentPage(page) ? $r('app.color.account_canvas') : Color.Transparent)
      .fontColor(this.isCurrentPage(page) ? $r('app.color.account_blue') : $r('app.color.account_muted'))
      .onClick(() => { this.showWorkspace(page); })
  }

  @Builder
  WorkspaceDetail() {
    Row() {
      Button($r('app.string.people_back'), { type: ButtonType.Normal })
        .fontColor($r('app.color.account_blue')).backgroundColor(Color.Transparent)
        .onClick(() => { this.workspaceQuery = ''; })
      Blank()
      Text($r('app.string.EntryAbility_label')).fontSize(17).fontWeight(FontWeight.Medium)
    }.width(FULL_WIDTH).padding(FORM_SPACING).backgroundColor($r('app.color.account_paper'))
    Column() {
      WorkspaceWeb({ address: this.apiOrigin, query: this.workspaceQuery, token: this.token })
    }.width(FULL_WIDTH).layoutWeight(1)
  }

  @Builder
  WorkspaceNavigation() {
    Row({ space: FORM_SPACING }) {
      this.NavigationButton($r('app.string.workspace_dashboard'), WorkspacePage.Home)
      if (this.role !== Role.Admin) {
        this.NavigationButton($r('app.string.workspace_course'), WorkspacePage.Feature)
      }
      this.NavigationButton($r('app.string.workspace_profile'), WorkspacePage.Profile)
    }.width(FULL_WIDTH).constraintSize({ maxWidth: CONTENT_MAX_WIDTH })
      .padding(FORM_SPACING).backgroundColor($r('app.color.account_paper'))
  }

  @Builder
  AdminDashboard() {
    Column({ space: FORM_SPACING }) {
      Row() {
        Text($r('app.string.EntryAbility_label')).fontSize(20).fontWeight(FontWeight.Bold)
          .fontColor($r('app.color.account_navy'))
      }.width(FULL_WIDTH).height(FIELD_HEIGHT)
      Column() {
        WorkspaceHome({
          address: this.apiOrigin, token: this.token, displayName: this.account?.display_name ?? '',
          onOpen: (role: string) => {
            this.initialPeopleRole = role;
            this.showWorkspace(WorkspacePage.Feature);
          },
          onAdditional: () => { this.openWorkspace('section=admin'); },
          onPendingImport: (id: number) => { this.openWorkspace('section=admin&batch=' + id); },
          onExpired: () => { this.workspaceExpired(); }
        })
      }.width(FULL_WIDTH).layoutWeight(1)
      this.ErrorLine()
    }.width(FULL_WIDTH).constraintSize({ maxWidth: CONTENT_MAX_WIDTH }).layoutWeight(1)
      .padding(FORM_SPACING).backgroundColor($r('app.color.account_paper'))
    this.WorkspaceNavigation()
  }

  @Builder
  TeachingDashboard() {
    Row() {
      Text($r('app.string.EntryAbility_label')).fontSize(19).fontWeight(FontWeight.Bold)
        .fontColor($r('app.color.account_navy'))
    }.width(FULL_WIDTH).height(FIELD_HEIGHT).padding({ left: FORM_SPACING, right: FORM_SPACING })
      .backgroundColor($r('app.color.account_paper'))
    Column() {
      WorkspaceWeb({ address: this.apiOrigin, query: 'embedded=1&section=dashboard&role=' + this.role, token: this.token })
    }.width(FULL_WIDTH).layoutWeight(1)
    this.WorkspaceNavigation()
  }

  @Builder
  MainScreen() {
      Scroll(this.pageScroller) {
        Column() {
          if (this.screen === AccountStep.Workspace) {
            this.WorkspacePanel()
          } else {
            this.AccountPanel()
          }
        }
        .width(FULL_WIDTH)
        .constraintSize({ maxWidth: this.screen === AccountStep.Workspace ? CONTENT_MAX_WIDTH : AUTH_CARD_WIDTH })
        .backgroundColor($r('app.color.account_paper'))
        .foregroundColor($r('app.color.account_ink'))
        .borderRadius(PANEL_RADIUS)
        .clip(true)
      }
      .width(FULL_WIDTH)
      .layoutWeight(1)
      .padding(FORM_SPACING)
      .align(this.screen === AccountStep.Workspace ? Alignment.Top : Alignment.Center)
      if (this.screen === AccountStep.Workspace) {
        this.WorkspaceNavigation()
      }
  }

  build() {
    Column() {
      if (this.launching) {
        LaunchScreen()
      } else if (this.workspaceQuery && this.screen === AccountStep.Workspace) {
        this.WorkspaceDetail()
      } else if (this.screen === AccountStep.Workspace && this.workspace === WorkspacePage.Home) {
        if (this.role === Role.Admin) this.AdminDashboard()
        else this.TeachingDashboard()
      } else {
        this.MainScreen()
      }
    }.width(FULL_WIDTH).height(FULL_WIDTH).backgroundColor($r('app.color.account_canvas'))
  }
}
