import Gaffer
import GafferArnold

# Shader parameters that were removed from Arnold, by shader name. Setting
# them in old scripts is ignored instead of raising a KeyError.
__removedParameters = {
	"imager_denoiser_noice" : { "variance" },
}

class __RemovedParameter( object ) :

	# Accepts and ignores whatever an old serialisation does with the plug,
	# e.g. `setValue()`, `setInput()` or accessing its children.
	def __getattr__( self, name ) :
		return lambda *args, **kw : None

	def __getitem__( self, key ) :
		return self

def __isRemovedParameter( plug, key ) :

	if plug.getName() != "parameters" :
		return False
	node = plug.node()
	if not isinstance( node, GafferArnold.ArnoldShader ) or not node.isSame( plug.parent() ) :
		return False
	removed = __removedParameters.get( node["name"].getValue(), () )
	if key not in removed :
		return False
	# Only while a script is loading, so live code still gets a KeyError
	script = node.ancestor( Gaffer.ScriptNode )
	return script is not None and script.isExecuting()

def __plugGetItemWrapper( originalGetItem ) :

	def getItem( self, key ) :
		try :
			return originalGetItem( self, key )
		except KeyError :
			if __isRemovedParameter( self, key ) :
				return __RemovedParameter()
			raise

	return getItem

Gaffer.Plug.__getitem__ = __plugGetItemWrapper( Gaffer.Plug.__getitem__ )
