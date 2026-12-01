import { FeedbackLine } from '../workspace/FeedbackLine';
import { NoticeTimer } from '../workspace/NoticeTimer';
import { PageNavigation } from '../workspace/PageNavigation';
import { util } from '@kit.ArkTS';
import { Role } from '../accounts/Roles';
import { ApiResponse } from '../network/ApiClient';
import { Course, CourseClient, CourseDraft, CourseJoinPreview, CourseWorkspace, JoinMode } from '../network/CourseClient';

const WIDTH: string = '100%';
const GAP: number = 12;
const FIELD_HEIGHT: number = 44;
const COURSES_PER_PAGE: number = 4;
const MODES: JoinMode[] = [JoinMode.Open, JoinMode.Code, JoinMode.Closed];
const MODE_LABELS: Resource[] = [$r('app.string.course_open'), $r('app.string.course_code_mode'),
  $r('app.string.course_closed')];

function courseError(code: string): Resource {
  switch (code) {
    case 'COURSE_NOT_FOUND': return $r('app.string.course_not_found');
    case 'COURSE_JOIN_UNAVAILABLE': return $r('app.string.course_join_unavailable');
    case 'COURSE_HAS_HISTORY': return $r('app.string.course_has_history');
    case 'COURSE_ARCHIVED': return $r('app.string.course_already_archived');
    case 'COURSE_FORBIDDEN': return $r('app.string.course_forbidden');
    case 'INVALID_INPUT': return $r('app.string.course_invalid');
    case 'NETWORK_UNAVAILABLE': return $r('app.string.connection_failed');
    default: return $r('app.string.request_failed');
  }
}

@Component
export struct CoursePanel {
  @Prop address: string = '';
  @Prop token: string = '';
  @Prop role: string = '';
  onSessionExpired: () => void = () => {};
  onNavigate: () => void = () => {};
  onOpenCourse: (courseId: number) => void = () => {};
  @State private selectedForDeletion: number = 0;
  @State private historical: boolean = false;
  @State private minePage: number = 1;
  @State private openPage: number = 1;
  @State private work: CourseWorkspace | null = null;
  @State private busy: boolean = false;
  @State private editing: boolean = false;
  @State private name: string = '';
  @State private term: string = '';
  @State private description: string = '';
  @State private modeIndex: number = 0;
  @State private code: string = '';
  @State private search: string = '';
  @State private notice: Resource | null = null;
  @State private failure: Resource | null = null;
  private activeSearch: string = '';
  private requestKey: string = '';
  private noticeTimer: NoticeTimer = new NoticeTimer();

  aboutToAppear(): void {
    this.noticeTimer.start();
    this.searchCourses();
  }

  aboutToDisappear(): void {
    this.noticeTimer.stop();
  }

  private showNotice(message: Resource): void {
    this.notice = message;
    this.noticeTimer.schedule(() => { this.notice = null; });
  }

  private visibleCourses(): Course[] {
    return this.work?.mine.filter((course: Course) => (course.archived || course.historical) === this.historical) ?? [];
  }

  private pageCount(length: number): number {
    return Math.max(1, Math.ceil(length / COURSES_PER_PAGE));
  }

  private coursePage(items: Course[], page: number): Course[] {
    const start = (page - 1) * COURSES_PER_PAGE;
    return items.slice(start, start + COURSES_PER_PAGE);
  }

  private client(): CourseClient {
    return new CourseClient(this.address, this.token);
  }

  private accepts(response: ApiResponse): boolean {
    if (response.error === 'SESSION_EXPIRED') this.onSessionExpired();
    else if (response.error !== '') this.failure = courseError(response.error);
    return response.error === '';
  }

  private async refresh(query: string): Promise<void> {
    const response = await this.client().list(this.role, query);
    if (this.accepts(response)) {
      this.work = JSON.parse(response.data) as CourseWorkspace;
      this.openPage = query === this.activeSearch ?
        Math.min(this.openPage, this.pageCount(this.work.available.length)) : 1;
      this.minePage = Math.min(this.minePage, this.pageCount(this.visibleCourses().length));
      this.activeSearch = query;
    }
  }

  private async searchCourses(): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    this.failure = null;
    try {
      await this.refresh(this.search.trim());
    } finally {
      this.busy = false;
    }
  }

  private startCourse(): void {
    this.name = '';
    this.term = '';
    this.description = '';
    this.modeIndex = 0;
    this.requestKey = util.generateRandomUUID();
    this.editing = true;
    this.noticeTimer.clear();
    this.notice = null;
    this.failure = null;
    this.onNavigate();
  }

  private async save(): Promise<void> {
    if (this.busy) return;
    const draft: CourseDraft = {
      name: this.name.trim(), term: this.term.trim(), description: this.description,
      join_mode: MODES[this.modeIndex], request_key: this.requestKey
    };
    if (!draft.name || !draft.term) {
      this.failure = $r('app.string.course_missing');
      return;
    }
    this.busy = true;
    this.failure = null;
    try {
      const response = await this.client().create(draft);
      if (!this.accepts(response)) return;
      const course = JSON.parse(response.data) as Course;
      this.showNotice($r('app.string.course_created', course.name));
      this.editing = false;
      await this.refresh(this.activeSearch);
    } finally {
      this.busy = false;
    }
  }

  private async confirmJoin(preview: CourseJoinPreview, changed: boolean): Promise<boolean> {
    const first = preview.conflicts[0];
    const details = [preview.course.name, preview.course.term + ' · ' + preview.course.teacher_name];
    if (changed) details.push('课次安排已更新，请重新确认。');
    if (first) {
      details.push('检测到 ' + preview.conflict_count + ' 处课次重叠');
      details.push('本课 ' + new Date(first.course_starts_at).toLocaleString() + ' 与「' + first.course_name + '」' +
        new Date(first.enrolled_starts_at).toLocaleString() + ' 重叠。');
      details.push('提示依据已发布的开课时间与签到截止。');
    } else {
      details.push(preview.scheduled_count > 0 ? '已发布课次暂未发现时间重叠。' : '暂无可核对的已发布课次。');
    }
    try {
      const choice = await this.getUIContext().getPromptAction().showDialog({
        title: $r('app.string.course_review_title'), message: details.join('\n'),
        buttons: [
          { text: $r('app.string.cancel'), color: $r('app.color.account_muted'), primary: true },
          { text: first ? $r('app.string.course_continue_join') : $r('app.string.course_confirm_join'),
            color: $r('app.color.account_blue') },
        ]
      });
      return choice.index === 1;
    } catch {
      return false;
    }
  }

  private async join(id?: number): Promise<void> {
    if (this.busy) return;
    const code = this.code.trim();
    if (id === undefined && !code) {
      this.failure = $r('app.string.course_code_missing');
      return;
    }
    this.busy = true;
    this.failure = null;
    this.noticeTimer.clear();
    this.notice = null;
    try {
      const client = this.client();
      let changed = false;
      while (true) {
        const reviewed = id === undefined ? await client.previewByCode(code) : await client.preview(id);
        if (!this.accepts(reviewed)) return;
        const preview = JSON.parse(reviewed.data) as CourseJoinPreview;
        const confirmed = await this.confirmJoin(preview, changed);
        if (!confirmed) return;
        const key = preview.conflict_key ?? '';
        const response = id === undefined ? await client.joinByCode(code, key) : await client.join(id, key);
        if (response.error === 'COURSE_SCHEDULE_CHANGED') {
          changed = true;
          continue;
        }
        if (!this.accepts(response)) return;
        const course = JSON.parse(response.data) as Course;
        if (id === undefined) this.code = '';
        this.showNotice($r('app.string.course_joined', course.name));
        await this.refresh(this.activeSearch);
        this.onNavigate();
        return;
      }
    } finally {
      this.busy = false;
    }
  }

  private async removeCourse(course: Course): Promise<void> {
    if (this.busy) return;
    this.busy = true;
    this.failure = null;
    this.noticeTimer.clear();
    this.notice = null;
    try {
      const response = await this.client().remove(course.id);
      this.selectedForDeletion = 0;
      if (!this.accepts(response)) {
        if (response.error === 'COURSE_HAS_HISTORY') await this.refresh(this.activeSearch);
        return;
      }
      if (this.work !== null) {
        const remaining: CourseWorkspace = {
          mine: this.work.mine.filter((item: Course) => item.id !== course.id), available: this.work.available
        };
        this.work = remaining;
        this.minePage = Math.min(this.minePage, this.pageCount(this.visibleCourses().length));
      }
      this.showNotice($r('app.string.course_deleted', course.name));
      this.onNavigate();
    } finally {
      this.busy = false;
    }
  }

  @Builder
  Editor() {
    Column({ space: GAP }) {
      Text($r('app.string.course_create')).fontSize(20).fontWeight(FontWeight.Bold)
      Text($r('app.string.course_name')).fontSize(14)
      TextInput({ text: this.name }).height(FIELD_HEIGHT).enabled(!this.busy)
        .onChange((value: string) => { this.name = value; })
      Text($r('app.string.course_term')).fontSize(14)
      TextInput({ text: this.term }).height(FIELD_HEIGHT).enabled(!this.busy)
        .onChange((value: string) => { this.term = value; })
      Text($r('app.string.course_modes')).fontSize(14)
      Select([{ value: MODE_LABELS[0] }, { value: MODE_LABELS[1] }, { value: MODE_LABELS[2] }])
        .selected(this.modeIndex).value(MODE_LABELS[this.modeIndex]).enabled(!this.busy)
        .onSelect((index: number) => { this.modeIndex = index; })
      Text($r('app.string.course_description')).fontSize(14)
      TextArea({ text: this.description, placeholder: $r('app.string.course_description') })
        .width(WIDTH).height(104).fontSize(15).fontColor($r('app.color.account_ink'))
        .backgroundColor($r('app.color.account_paper')).border({ width: 1, color: $r('app.color.account_canvas') })
        .borderRadius(GAP).padding(GAP).enabled(!this.busy)
        .onChange((value: string) => { this.description = value; })
      Row({ space: GAP }) {
        Button($r('app.string.course_save')).enabled(!this.busy).backgroundColor($r('app.color.account_blue'))
          .onClick(() => { this.save(); })
        Button($r('app.string.cancel'), { type: ButtonType.Normal }).enabled(!this.busy)
          .backgroundColor(Color.Transparent).fontColor($r('app.color.account_blue'))
          .onClick(() => { this.failure = null; this.editing = false; })
      }
    }.width(WIDTH).alignItems(HorizontalAlign.Start).padding(GAP)
      .backgroundColor($r('app.color.account_canvas')).borderRadius(GAP)
  }

  @Builder
  CourseCard(course: Course, canJoin: boolean) {
    Column({ space: GAP }) {
      Text(course.term + ' · ' + course.teacher_name).fontSize(13).fontColor($r('app.color.account_muted'))
      Text(course.name).fontSize(19).fontWeight(FontWeight.Bold)
      if (course.description) {
        Text(course.description).fontSize(14)
      }
      if (course.member_count !== undefined) {
        Row({ space: GAP }) {
          Text(MODE_LABELS[MODES.indexOf(course.join_mode)]).fontSize(13).fontColor($r('app.color.account_blue'))
          Text($r('app.string.course_count', course.member_count)).fontSize(13)
        }
      }
      if (course.join_code !== undefined) {
        Row({ space: GAP }) {
          Text($r('app.string.course_code')).fontSize(13)
          Text(course.join_code).copyOption(CopyOptions.LocalDevice).fontSize(14).fontWeight(FontWeight.Bold)
        }
      }
      if (canJoin) {
        Button($r('app.string.course_add')).enabled(!this.busy).backgroundColor($r('app.color.account_blue'))
          .onClick(() => { this.join(course.id); })
      } else {
        Row({ space: GAP }) {
          Button($r('app.string.workspace_detail'), { type: ButtonType.Normal })
            .backgroundColor($r('app.color.account_paper')).fontColor($r('app.color.account_blue'))
            .onClick(() => { this.onOpenCourse(course.id); })
          if (this.role === Role.Teacher && course.can_delete && this.selectedForDeletion !== course.id) {
            Button($r('app.string.course_delete'), { type: ButtonType.Normal }).enabled(!this.busy)
              .backgroundColor(Color.Transparent).fontColor($r('app.color.account_error'))
              .onClick(() => { this.selectedForDeletion = course.id; })
          }
        }.width(WIDTH)
        if (this.selectedForDeletion === course.id) {
          Text($r('app.string.course_delete_prompt', course.name)).fontSize(14)
          Row({ space: GAP }) {
            Button($r('app.string.cancel')).enabled(!this.busy).onClick(() => { this.selectedForDeletion = 0; })
            Button($r('app.string.course_delete_confirm')).enabled(!this.busy).backgroundColor($r('app.color.account_error'))
              .onClick(() => { this.removeCourse(course); })
          }
        }
      }
    }.width(WIDTH).alignItems(HorizontalAlign.Start).padding(GAP)
      .backgroundColor($r('app.color.account_canvas')).borderRadius(GAP)
  }

  @Builder
  StudentSearch() {
    Row({ space: GAP }) {
      TextInput({ text: this.code, placeholder: $r('app.string.course_code') })
        .layoutWeight(1).height(FIELD_HEIGHT).enabled(!this.busy).onChange((value: string) => { this.code = value; })
      Button($r('app.string.course_submit_code')).enabled(!this.busy).onClick(() => { this.join(); })
    }.width(WIDTH)
    Text($r('app.string.course_open')).fontSize(20).fontWeight(FontWeight.Bold)
    Row({ space: GAP }) {
      TextInput({ text: this.search, placeholder: $r('app.string.course_search_placeholder') })
        .layoutWeight(1).height(FIELD_HEIGHT).enabled(!this.busy).onChange((value: string) => { this.search = value; })
        .enterKeyType(EnterKeyType.Search).onSubmit(() => { this.searchCourses(); })
      Button($r('app.string.course_search')).enabled(!this.busy).onClick(() => { this.searchCourses(); })
    }.width(WIDTH)
    if (this.work !== null && this.work.available.length === 0) {
      Text($r('app.string.course_empty_open')).fontSize(14).fontColor($r('app.color.account_muted'))
    }
    if (this.pageCount(this.work?.available.length ?? 0) > 1) {
      PageNavigation({
        page: this.openPage, hasNext: this.openPage < this.pageCount(this.work?.available.length ?? 0), busy: this.busy,
        onPrevious: () => { this.openPage -= 1; },
        onNext: () => { this.openPage += 1; }
      })
    }
    ForEach(this.coursePage(this.work?.available ?? [], this.openPage), (course: Course) => {
      this.CourseCard(course, true)
    }, (course: Course) => course.id.toString())
  }

  build() {
    Column({ space: GAP }) {
      Row({ space: GAP }) {
        Text(this.role === Role.Teacher ? $r('app.string.course_teacher_title') : $r('app.string.course_student_title'))
          .fontSize(24).fontWeight(FontWeight.Bold).layoutWeight(1)
        if (this.role === Role.Teacher && !this.editing) {
          Button($r('app.string.course_create')).enabled(!this.busy).backgroundColor($r('app.color.account_blue'))
            .onClick(() => { this.startCourse(); })
        }
      }.width(WIDTH)
      if (this.editing) {
        this.Editor()
      }
      if (this.notice !== null) {
        FeedbackLine({ message: this.notice, onDismiss: () => { this.noticeTimer.clear(); this.notice = null; } })
      }
      if (this.failure !== null) {
        FeedbackLine({ message: this.failure, error: true, onDismiss: () => { this.failure = null; } })
        if (this.work === null && !this.editing) {
          Button($r('app.string.course_reload')).enabled(!this.busy).onClick(() => { this.searchCourses(); })
        }
      }
      if (this.busy) {
        Text($r('app.string.people_busy')).fontSize(14)
      }
      if (this.work !== null) {
        Row({ space: GAP }) {
          Button($r('app.string.course_current'), { type: ButtonType.Normal })
            .backgroundColor(this.historical ? Color.Transparent : $r('app.color.account_canvas'))
            .fontColor($r('app.color.account_blue')).onClick(() => { this.historical = false; this.minePage = 1; })
          Button($r('app.string.course_history'), { type: ButtonType.Normal })
            .backgroundColor(this.historical ? $r('app.color.account_canvas') : Color.Transparent)
            .fontColor($r('app.color.account_blue')).onClick(() => { this.historical = true; this.minePage = 1; })
        }
        if (this.visibleCourses().length === 0) {
          Text(this.historical ? $r('app.string.course_history_empty') :
            this.role === Role.Teacher ? $r('app.string.course_empty_teacher') : $r('app.string.course_empty_student'))
            .fontSize(14).fontColor($r('app.color.account_muted'))
        }
      }
      if (this.pageCount(this.visibleCourses().length) > 1) {
        PageNavigation({
          page: this.minePage, hasNext: this.minePage < this.pageCount(this.visibleCourses().length), busy: this.busy,
          onPrevious: () => { this.minePage -= 1; },
          onNext: () => { this.minePage += 1; }
        })
      }
      ForEach(this.coursePage(this.visibleCourses(), this.minePage), (course: Course) => {
        this.CourseCard(course, false)
      }, (course: Course) => JSON.stringify(course))
      if (this.role === Role.Student && !this.historical) {
        this.StudentSearch()
      }
    }.width(WIDTH).alignItems(HorizontalAlign.Start)
  }
}
