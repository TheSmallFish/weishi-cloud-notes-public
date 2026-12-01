import { request } from './request.js'

const PATH = '/api/courses'

function joinPath(path, conflictKey) {
  return PATH + path + (conflictKey ? '?' + new URLSearchParams({ conflict_key: conflictKey }) : '')
}

export const courses = {
  list(role, q) { return request(PATH + '?' + new URLSearchParams({ role, q })) },
  create(body) { return request(PATH, 'POST', body) },
  preview(id) { return request(PATH + '/' + id + '/join/preview', 'POST') },
  previewCode(code) { return request(PATH + '/join-code/preview', 'POST', { code }) },
  join(id, conflictKey) { return request(joinPath('/' + id + '/join', conflictKey), 'POST') },
  joinCode(code, conflictKey) { return request(joinPath('/join-code', conflictKey), 'POST', { code }) },
}
