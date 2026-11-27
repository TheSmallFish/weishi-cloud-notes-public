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

// 唯实云记项目组将模板首页改为服务连通检查页。
import { checkApiHealth, ConnectionResult } from '../network/HealthClient';

const PAGE_PADDING: number = 24;
const CONTENT_MAX_WIDTH: number = 500;
const CONTROL_SPACING: number = 16;
const APP_TITLE_SIZE: number = 30;

@Entry
@Component
struct Index {
  @State address: string = '';
  @State status: Resource = $r('app.string.connection_idle');
  @State checking: boolean = false;

  private async checkConnection(): Promise<void> {
    this.checking = true;
    this.status = $r('app.string.connection_running');
    try {
      const result = await checkApiHealth(this.address);
      switch (result) {
        case ConnectionResult.Connected:
          this.status = $r('app.string.connection_ok');
          break;
        case ConnectionResult.InvalidAddress:
          this.status = $r('app.string.connection_invalid_address');
          break;
        case ConnectionResult.UnexpectedResponse:
          this.status = $r('app.string.connection_unexpected');
          break;
        case ConnectionResult.Unreachable:
          this.status = $r('app.string.connection_failed');
          break;
      }
    } catch {
      this.status = $r('app.string.connection_failed');
    } finally {
      this.checking = false;
    }
  }

  build() {
    Scroll() {
      Column({ space: CONTROL_SPACING }) {
        Text($r('app.string.EntryAbility_label'))
          .fontSize(APP_TITLE_SIZE)
          .fontWeight(FontWeight.Bold)
        Text($r('app.string.connection_title'))
          .fontWeight(FontWeight.Medium)
        TextInput({ placeholder: $r('app.string.connection_address'), text: this.address })
          .enabled(!this.checking)
          .onChange((value: string) => {
            this.address = value;
          })
        Button($r('app.string.connection_action'))
          .enabled(!this.checking)
          .onClick(() => {
            this.checkConnection();
          })
        Text(this.status)
      }
      .width('100%')
      .constraintSize({ maxWidth: CONTENT_MAX_WIDTH })
      .padding(PAGE_PADDING)
      .alignItems(HorizontalAlign.Start)
    }
    .align(Alignment.Center)
    .height('100%')
    .width('100%')
  }
}
