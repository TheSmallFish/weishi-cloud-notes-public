import { request } from './request.js'

const PATH = '/api/courses'

export const courses = {
  list(role, q) { return request(PATH + '?' + new URLSearchParams({ role, q })) },
  create(body) { return request(PATH, 'POST', body) },
  join(id) { return request(PATH + '/' + id + '/join', 'POST') },
  joinCode(code) { return request(PATH + '/join-code', 'POST', { code }) },
}
