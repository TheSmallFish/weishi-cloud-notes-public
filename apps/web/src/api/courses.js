import { request } from './request.js'

const PATH = '/api/courses'

function joinPath(path, conflictKey) {
  return PATH + path + (conflictKey ? '?' + new URLSearchParams({ conflict_key: conflictKey }) : '')
}

export const courses = {
  page(role, section, q, page, pageSize) {
    return request(PATH + '/page?' + new URLSearchParams({ role, section, q, page, page_size: pageSize }))
  },
  create(body) { return request(PATH, 'POST', body) },
  preview(id) { return request(PATH + '/' + id + '/join/preview', 'POST') },
  previewCode(code) { return request(PATH + '/join-code/preview', 'POST', { code }) },
  join(id, conflictKey) { return request(joinPath('/' + id + '/join', conflictKey), 'POST') },
  joinCode(code, conflictKey) { return request(joinPath('/join-code', conflictKey), 'POST', { code }) },
}

export const COURSE_SEARCH_LIMIT = 120
