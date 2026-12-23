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

import { common } from '@kit.AbilityKit';
import { DesktopSync } from '../cards/DesktopSync';
import { webview } from '@kit.ArkWeb';
import { LaunchScreen } from '../workspace/LaunchScreen';
import { AuthLayout } from '../accounts/AuthLayout';
import { FeedbackLine } from '../workspace/FeedbackLine';
import { WorkspaceAccountAction, WorkspaceWeb } from '../workspace/WorkspaceWeb';
import { roleLabel } from '../accounts/Roles';
import { AccountView, AuthResult, changePassword, signIn, signOut } from '../network/AuthClient';

const STARTUP_MS: number = 2000;
const FULL_WIDTH: string = '100%';
const FORM_SPACING: number = 12;
const FIELD_HEIGHT: number = 50;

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
  private token: string = '';
  private initialSection: string = 'dashboard';
  private workspaceController: webview.WebviewController = new webview.WebviewController();

  private sync?: DesktopSync;

  onPageShow(): void {
    this.sync?.resume();
  }

  onPageHide(): void {
    this.sync?.pause();
  }

  private startupTimer: number = -1;

  aboutToAppear(): void {
    if (!this.launching) return;
    this.startupTimer = setTimeout(() => {
      this.launching = false;
      this.startupTimer = -1;
    }, STARTUP_MS);
  }

  aboutToDisappear(): void {
    this.sync?.stop();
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
    this.sync?.stop();
    this.sync = undefined;
    if (screen === AccountStep.Workspace) {
      const context = this.getUIContext().getHostContext() as common.UIAbilityContext;
      this.sync = new DesktopSync(context, this.apiOrigin, this.token, this.role, () => {
        this.resetSession();
        this.error = $r('app.string.session_expired');
      });
      this.sync.resume();
      this.workspaceController = new webview.WebviewController();
    }
    this.screen = screen;
  }

  private resetSession(): void {
    AppStorage.setOrCreate<string>('labEntry', '');
    this.account = null;
    this.token = '';
    this.role = '';
    this.initialSection = 'dashboard';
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

  private workspaceAccountAction(action: WorkspaceAccountAction): void {
    if (this.screen !== AccountStep.Workspace) return;
    switch (action) {
      case WorkspaceAccountAction.SessionExpired:
        this.resetSession();
        this.error = $r('app.string.session_expired');
        break;
      case WorkspaceAccountAction.SignedOut:
        this.resetSession();
        break;
      case WorkspaceAccountAction.ChangePassword:
        this.initialSection = 'account';
        this.show(AccountStep.Password);
        break;
      case WorkspaceAccountAction.SwitchRole:
        this.role = '';
        this.show(AccountStep.Roles);
        break;
    }
  }

  onBackPress(): boolean {
    if (this.screen === AccountStep.Password && this.account !== null && !this.account.must_change_password) {
      this.show(AccountStep.Workspace);
      return true;
    }
    if (this.screen !== AccountStep.Workspace) return false;
    try {
      if (!this.workspaceController.accessBackward()) return false;
      this.workspaceController.backward();
      return true;
    } catch {
      return false;
    }
  }

  @Styles
  LoginInputStyle() {
    .width(FULL_WIDTH)
    .height(FIELD_HEIGHT)
    .backgroundColor($r('app.color.account_canvas'))
    .border({ width: 1, color: $r('app.color.account_line') })
    .borderRadius(13)
  }

  @Builder
  LoginFields() {
    Column({ space: 16 }) {
      Text($r('app.string.account_login')).fontSize(29).fontWeight(FontWeight.Bold)
        .margin({ bottom: 2 })
      Column({ space: 7 }) {
        Text($r('app.string.login_name')).fontSize(14).fontWeight(FontWeight.Medium)
        TextInput({ text: this.loginName, placeholder: $r('app.string.login_placeholder') })
          .LoginInputStyle().fontColor($r('app.color.account_ink')).enabled(!this.busy)
          .onChange((value: string) => { this.loginName = value; })
      }.width(FULL_WIDTH).alignItems(HorizontalAlign.Start)
      Column() {
        Row() {
          Text($r('app.string.account_password')).fontSize(14).fontWeight(FontWeight.Medium)
          Blank()
          Button($r('app.string.password_help'), { type: ButtonType.Normal })
            .height(44).padding({ left: 10, right: 6 }).backgroundColor(Color.Transparent)
            .fontColor($r('app.color.account_blue')).fontSize(14)
            .onClick(() => { this.help = !this.help; })
        }.width(FULL_WIDTH)
        TextInput({ text: this.password, placeholder: $r('app.string.password_placeholder') })
          .LoginInputStyle().fontColor($r('app.color.account_ink')).type(InputType.Password).enabled(!this.busy)
          .enterKeyType(EnterKeyType.Go).onSubmit(() => { this.login(); })
          .onChange((value: string) => { this.password = value; })
      }.width(FULL_WIDTH)
      if (this.help) {
        Text($r('app.string.password_help_detail')).fontSize(14).fontColor($r('app.color.account_muted'))
      }
      Button(this.busy ? $r('app.string.login_loading') : $r('app.string.account_login'), { type: ButtonType.Normal })
        .width(FULL_WIDTH).height(FIELD_HEIGHT).borderRadius(FIELD_HEIGHT / 2).enabled(!this.busy)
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
          .LoginInputStyle().fontColor($r('app.color.account_ink')).type(InputType.Password).enabled(!this.busy)
          .onChange((value: string) => { this.current = value; })
      }
      Text($r('app.string.new_password')).fontSize(14)
      TextInput({ text: this.next, placeholder: $r('app.string.new_password') })
        .LoginInputStyle().fontColor($r('app.color.account_ink')).type(InputType.Password).enabled(!this.busy)
        .onChange((value: string) => { this.next = value; })
      Text($r('app.string.confirm_password')).fontSize(14)
      TextInput({ text: this.repeated, placeholder: $r('app.string.confirm_password') })
        .LoginInputStyle().fontColor($r('app.color.account_ink')).type(InputType.Password).enabled(!this.busy)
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
            this.initialSection = 'dashboard';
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
      if (this.screen === AccountStep.Login) this.LoginFields()
      else if (this.screen === AccountStep.Password) this.PasswordFields()
      else this.RoleChoices()
      this.ErrorLine()
    }.width(FULL_WIDTH)
  }

  @Builder
  ErrorLine() {
    if (this.error !== null) {
      FeedbackLine({ message: this.error, error: true, onDismiss: () => { this.error = null; } })
    }
  }

  build() {
    Column() {
      if (this.launching) {
        LaunchScreen()
      } else if (this.screen === AccountStep.Workspace) {
        WorkspaceWeb({
          address: this.apiOrigin,
          query: 'embedded=1&role=' + encodeURIComponent(this.role) + '&section=' + this.initialSection,
          token: this.token,
          loginName: this.account?.login_name ?? this.loginName,
          controller: this.workspaceController,
          onAccountAction: (action: WorkspaceAccountAction) => { this.workspaceAccountAction(action); }
        })
      } else {
        AuthLayout({ content: () => { this.AccountPanel(); } })
      }
    }.width(FULL_WIDTH).height(FULL_WIDTH).backgroundColor($r('app.color.account_canvas'))
  }
}
