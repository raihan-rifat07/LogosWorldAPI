export const ratingOptions = [
  {
    value: 'safe',
    label: 'Safe',
    description: 'Ordinary public image'
  },
  {
    value: 'sensitive',
    label: 'Sensitive',
    description: 'Image to browse with care'
  },
  {
    value: 'hidden',
    label: 'Hidden',
    description: 'Admin-hidden or non-public image'
  }
]

export function ratingLabel(value) {
  return ratingOptions.find((item) => item.value === value)?.label || value
}

export function ratingTagType(value) {
  if (value === 'safe') return 'success'
  if (value === 'sensitive') return 'warning'
  return 'info'
}
