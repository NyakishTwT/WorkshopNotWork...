import http from 'k6/http';
import { check } from 'k6';

export const options = {
  stages: [
    { duration: '10s', target: 20 },
    { duration: '30s', target: 20 },
    { duration: '5s',  target: 0  },
  ],
};

export default function () {
  const res = http.get('http://app:8000/');
  check(res, { 'status is 200': (r) => r.status === 200 });
}