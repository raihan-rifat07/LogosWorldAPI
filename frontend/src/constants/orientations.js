export const orientationOptions = [
  { value: 'landscape', label: 'Landscape' },
  { value: 'portrait', label: 'Portrait' },
  { value: 'square', label: 'Square' }
]

export function orientationLabel(value) {
  return orientationOptions.find((item) => item.value === value)?.label || value || 'Unknown'
}
