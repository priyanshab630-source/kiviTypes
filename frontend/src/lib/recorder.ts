import { useCallback, useRef, useState } from 'react'

export function useRecorder() {
  const [recording, setRecording] = useState(false)
  const [seconds, setSeconds] = useState(0)
  const [error, setError] = useState('')
  const recorder = useRef<MediaRecorder | null>(null)
  const chunks = useRef<Blob[]>([])
  const timer = useRef<number | null>(null)
  const stream = useRef<MediaStream | null>(null)

  const stop = useCallback(() => {
    if (recorder.current && recorder.current.state !== 'inactive') recorder.current.stop()
    if (timer.current) window.clearInterval(timer.current)
    timer.current = null
    setRecording(false)
  }, [])

  const start = useCallback(async () => {
    setError('')
    try {
      const media = await navigator.mediaDevices.getUserMedia({ audio: true })
      stream.current = media
      const options: MediaRecorderOptions = {}
      if (MediaRecorder.isTypeSupported('audio/webm')) options.mimeType = 'audio/webm'
      const mr = new MediaRecorder(media, options)
      recorder.current = mr
      chunks.current = []
      mr.ondataavailable = (event) => {
        if (event.data.size > 0) chunks.current.push(event.data)
      }
      mr.start()
      setSeconds(0)
      setRecording(true)
      timer.current = window.setInterval(() => setSeconds((value) => value + 1), 1000)
    } catch {
      setError('Microphone permission was not available. You can still type your thoughts.')
    }
  }, [])

  const finish = useCallback(
    () =>
      new Promise<Blob | null>((resolve) => {
        const mr = recorder.current
        if (!mr) return resolve(null)
        mr.onstop = () => {
          const blob = new Blob(chunks.current, { type: mr.mimeType || 'audio/webm' })
          stream.current?.getTracks().forEach((track) => track.stop())
          stream.current = null
          resolve(blob.size > 0 ? blob : null)
        }
        mr.stop()
        if (timer.current) window.clearInterval(timer.current)
        timer.current = null
        setRecording(false)
      }),
    [],
  )

  return { recording, seconds, error, start, stop, finish }
}
