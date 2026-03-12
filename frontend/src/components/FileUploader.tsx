import { Upload, Button, message } from 'antd'
import { UploadOutlined } from '@ant-design/icons'
import type { UploadFile } from 'antd'
import { useState } from 'react'
import { uploadFile, type FileType } from '../api/files'

interface Props {
  projectId: string
  fileType: FileType
  accept?: string
  label?: string
  onSuccess?: (filename: string) => void
}

export default function FileUploader({ projectId, fileType, accept, label, onSuccess }: Props) {
  const [fileList, setFileList] = useState<UploadFile[]>([])
  const [uploading, setUploading] = useState(false)

  const handleUpload = async () => {
    const file = fileList[0]?.originFileObj
    if (!file) return
    setUploading(true)
    try {
      const result = await uploadFile(projectId, file, fileType)
      message.success(`${result.filename} 上传成功`)
      setFileList([])
      onSuccess?.(result.filename)
    } catch {
      message.error('上传失败，请重试')
    } finally {
      setUploading(false)
    }
  }

  return (
    <div>
      <Upload
        accept={accept}
        fileList={fileList}
        beforeUpload={(file) => {
          setFileList([file as unknown as UploadFile])
          return false
        }}
        onRemove={() => setFileList([])}
      >
        <Button icon={<UploadOutlined />}>{label ?? '选择文件'}</Button>
      </Upload>
      {fileList.length > 0 && (
        <Button
          type="primary"
          onClick={handleUpload}
          loading={uploading}
          style={{ marginTop: 8 }}
        >
          上传
        </Button>
      )}
    </div>
  )
}
